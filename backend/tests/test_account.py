"""Deleting a person's account, revoking tokens at the platform, and names read live instead of stored."""

import time
from urllib.parse import parse_qs

import httpx
import pytest

from app.api.account import get_http as account_http
from app.api.meta import get_http as meta_http
from app.api.tiktok import get_http as tiktok_http
from app.api.youtube import get_http as youtube_http
from app.config import Settings, get_settings
from app.services import account, bio, media, meta, pinterest, tiktok, youtube
from app.store import docs
from app.store.users import get_secret, put_secret, put_setting

YT = Settings(youtube_client_id="cid", youtube_client_secret="csec")
PIN = Settings(pinterest_app_id="pid", pinterest_app_secret="psec")


class Calls:
    """A fake for every platform: records each request, answers 200 (or `status`)."""

    def __init__(self, status=200, body=None):
        self.seen, self.status, self.body = [], status, body or {}

    def __call__(self, req):
        self.seen.append(req)
        return httpx.Response(self.status, json=self.body)

    def client(self):
        return httpx.Client(transport=httpx.MockTransport(self))

    def urls(self):
        return [f"{r.method} {r.url.copy_with(query=None)}" for r in self.seen]


def _youtube(db):
    put_secret(db, "youtube_tokens", {"access_token": "at", "refresh_token": "rt", "expires_at": time.time() + 3600})


def _tiktok(db):
    put_secret(db, "tiktok_tokens", {"access_token": "tt", "refresh_token": "tr", "refresh_expires_at": time.time() + 9e5})


def _meta(db):
    put_secret(db, meta.SECRET, {"access_token": "mt", "expires_at": None, "instagram": None, "facebook": None})


# --- Revoking at the platform ------------------------------------------------------------------------

def test_revokes_ask_each_platform_to_drop_the_token(db):
    _youtube(db), _tiktok(db), _meta(db)
    calls = Calls()
    youtube.revoke(db, calls.client())
    tiktok.revoke(db, Settings(tiktok_client_key="ck", tiktok_client_secret="cs"), calls.client())
    meta.revoke(db, calls.client())
    assert calls.urls() == ["POST https://oauth2.googleapis.com/revoke", "POST https://open.tiktokapis.com/v2/oauth/revoke/",
                            f"DELETE {meta.GRAPH}/me/permissions"]
    google, tik, fb = calls.seen
    assert parse_qs(google.content.decode()) == {"token": ["rt"]}
    assert parse_qs(tik.content.decode()) == {"client_key": ["ck"], "client_secret": ["cs"], "token": ["tt"]}
    assert fb.url.params["access_token"] == "mt"


def test_a_refused_revoke_or_no_login_never_raises(db):
    youtube.revoke(db, Calls().client())  # nothing connected: nothing to ask
    _youtube(db)
    youtube.revoke(db, Calls(status=400, body={"error": "invalid_token"}).client())
    broken = httpx.Client(transport=httpx.MockTransport(lambda r: (_ for _ in ()).throw(httpx.ConnectError("down"))))
    youtube.revoke(db, broken)


def test_disconnecting_revokes_then_forgets_the_token(client, db):
    calls = Calls(status=400)  # even when the platform refuses, the hub forgets the token
    for dep in (youtube_http, tiktok_http, meta_http):
        client.app.dependency_overrides[dep] = calls.client
    client.app.dependency_overrides[get_settings] = lambda: Settings(
        youtube_client_id="cid", youtube_client_secret="csec", tiktok_client_key="ck", tiktok_client_secret="cs")
    _youtube(db), _tiktok(db), _meta(db)
    assert client.post("/api/youtube/disconnect").status_code == 200
    assert client.post("/api/tiktok/disconnect").status_code == 200
    assert client.post("/api/meta/disconnect").status_code == 200
    assert len(calls.seen) == 3
    assert not get_secret(db, "youtube_tokens") and not get_secret(db, "tiktok_tokens") and not get_secret(db, meta.SECRET)


# --- Names read live ---------------------------------------------------------------------------------

def _pinterest(db, **extra):
    put_secret(db, pinterest.SECRET, {"access_token": "pa", "refresh_token": "pr", "expires_at": time.time() + 9e5,
                                      "sandbox": True, "board_id": "b1", **extra})


def test_pinterest_names_come_from_pinterest_and_are_cached_not_stored(db):
    _pinterest(db, username="old", board_name="Old")  # saved by an older version
    def handler(req):
        handler.n += 1
        return httpx.Response(200, json={"username": "achados"} if req.url.path.endswith("/user_account") else {"name": "Cozinha"})
    handler.n = 0
    c = httpx.Client(transport=httpx.MockTransport(handler))
    assert pinterest.names(db, PIN, c) == {"username": "achados", "board_name": "Cozinha"}
    assert pinterest.names(db, PIN, c) == {"username": "achados", "board_name": "Cozinha"} and handler.n == 2
    assert pinterest.connection(db, PIN) == {"connected": True, "board_id": "b1"}


def test_pinterest_rewrites_drop_names_an_older_version_saved(db):
    _pinterest(db, username="old", board_name="Old", expires_at=time.time() - 1)
    c = httpx.Client(transport=httpx.MockTransport(
        lambda r: httpx.Response(200, json={"access_token": "new", "refresh_token": "pr2", "expires_in": 2592000})))
    pinterest.access_token(db, PIN, c)
    saved = get_secret(db, pinterest.SECRET)
    assert "username" not in saved and "board_name" not in saved and saved["board_id"] == "b1"


def test_pinterest_names_unreadable_show_as_unknown(db):
    _pinterest(db)
    assert pinterest.names(db, PIN, Calls(status=500).client()) == {"username": None, "board_name": None}
    assert pinterest.names(db, PIN, Calls().client()) == {"username": None, "board_name": None}  # empty answer


def test_youtube_channel_name_comes_from_youtube(db):
    _youtube(db)
    put_secret(db, "youtube_tokens", {**get_secret(db, "youtube_tokens"), "channel_title": "Old"})
    calls = Calls(body={"items": [{"id": "UC1", "snippet": {"title": "Achados"}}]})
    assert youtube.names(db, YT, calls.client()) == {"channel": "Achados"}
    assert calls.seen[0].headers["authorization"] == "Bearer at"
    assert youtube.connection(db) == {"connected": True}


# --- Deleting the account ----------------------------------------------------------------------------

def test_deleting_the_account_removes_everything_the_hub_keeps(client, db):
    put_setting(db, "formats", {"telegram": ["text"]})
    _youtube(db)
    folder = media.media_root(db.uid)
    folder.mkdir(parents=True)
    (folder / "v.mp4").write_bytes(b"\x00")
    bio.items_path(db.uid).parent.mkdir(parents=True, exist_ok=True)
    bio.items_path(db.uid).write_text("{}", encoding="utf-8")
    calls = Calls()
    client.app.dependency_overrides[account_http] = calls.client

    assert client.post("/api/account/delete", json={"email": "someone@else.com"}).status_code == 422
    assert db.user_ref().get().exists
    resp = client.post("/api/account/delete", json={"email": " U1@example.com "})
    assert resp.status_code == 204 and "__session=" in resp.headers.get("set-cookie", "")
    assert not db.user_ref().get().exists
    assert not any(db.col(table).get() for table in docs.TABLES)  # no row of theirs left anywhere
    assert not folder.exists() and not bio.items_path(db.uid).exists()
    assert "POST https://oauth2.googleapis.com/revoke" in calls.urls()


def test_deleting_drops_the_persons_scheduled_jobs(db):
    class Sched:
        def __init__(self):
            self.jobs = {"publish_due:u1", "cleanup:u1", "cleanup:u2"}

        def get_job(self, job_id):
            return job_id in self.jobs or None

        def remove_job(self, job_id):
            self.jobs.discard(job_id)

    s = Sched()
    account.delete(db, get_settings(), Calls().client(), s)
    assert s.jobs == {"cleanup:u2"}


def test_deleting_the_page_owner_empties_the_public_page(client, db, tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "bio_dir", str(tmp_path))
    bio.publish({"config": {"title": "Achados da Ana"}, "items": []}, tmp_path)
    assert "Achados da Ana" in (tmp_path / "index.html").read_text(encoding="utf-8")
    client.app.dependency_overrides[account_http] = Calls().client
    assert client.post("/api/account/delete", json={"email": "u1@example.com"}).status_code == 204
    page = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "Achados da Ana" not in page and not bio.items_path(db.uid).exists()  # nothing of theirs left, nothing rebuilt
    assert not bio._owner


def test_a_renewal_leaves_the_callers_client_open(db):
    put_secret(db, "tiktok_tokens", {"access_token": "old", "refresh_token": "tr", "expires_at": time.time() - 1,
                                     "refresh_expires_at": time.time() + 9e5})
    c = Calls(body={"access_token": "new", "refresh_token": "tr2", "expires_in": 86400, "refresh_expires_in": 9e5}).client()
    assert tiktok.access_token(db, Settings(tiktok_client_key="ck", tiktok_client_secret="cs"), c) == "new"
    assert not c.is_closed


def test_every_name_read_gives_up_after_the_same_few_seconds(db):
    from app.config import NAME_TIMEOUT
    from app.services import telegram
    seen = []

    def handler(req):
        seen.append(req.extensions["timeout"]["read"])
        return httpx.Response(200, json={"ok": True, "result": {"id": -1, "title": "Canal", "username": "bot"}})

    c = httpx.Client(timeout=30, transport=httpx.MockTransport(handler))
    s = Settings(telegram_bot_token="BOT")
    telegram.names({"chat_id": "-1"}, s, c)
    telegram.bot_username(s, c)
    assert seen == [NAME_TIMEOUT, NAME_TIMEOUT] == [5, 5]
