"""Threads: its own login (60-day tokens, renewed), the publisher, the post text, wiring."""

import time
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from app.api.integrations import get_http as integrations_http
from app.config import Settings
from app.publishers.base import SkipChannel
from app.publishers.threads import ThreadsPublisher
from app.scheduler import make_context
from app.services import integrations, threads
from app.store.users import get_secret, put_secret

SETTINGS = Settings(threads_app_id="tapp", threads_app_secret="tsec", hub_url="https://hub.example")
DAY = 86400


def _connect(db, issued=None, expires=None):
    now = time.time()
    put_secret(db, threads.SECRET, {"access_token": "lt", "user_id": "77",
                                    "issued_at": issued or now, "expires_at": expires or now + 60 * DAY})


def threads_http(seen=None):
    def handler(req):
        path = req.url.path
        if seen is not None:
            seen.append((req.method, path, parse_qs(req.content.decode()) if req.method == "POST" else dict(req.url.params)))
        if path == "/oauth/access_token":
            return httpx.Response(200, json={"access_token": "short", "user_id": 77})
        if path == "/access_token":
            return httpx.Response(200, json={"access_token": "long", "expires_in": 60 * DAY})
        if path == "/refresh_access_token":
            return httpx.Response(200, json={"access_token": "renewed", "expires_in": 60 * DAY})
        if path.endswith("/me"):
            return httpx.Response(200, json={"id": "77", "username": "achados"})
        return httpx.Response(404, json={"error": {"message": "unexpected"}})
    return httpx.Client(transport=httpx.MockTransport(handler))


# --- Login ------------------------------------------------------------------------------------------

def test_login_url_and_missing_keys(db):
    q = parse_qs(urlparse(threads.start_login(db, SETTINGS)).query)
    assert q["client_id"] == ["tapp"] and q["scope"] == ["threads_basic,threads_content_publish"]
    assert q["redirect_uri"] == ["https://hub.example/api/threads/callback"]
    with pytest.raises(threads.ThreadsError, match="THREADS_APP_ID"):
        threads.start_login(db, Settings())


def test_login_trades_the_code_for_a_60_day_token(db):
    seen = []
    with pytest.raises(threads.ThreadsError, match="doesn't match"):
        threads.finish_login(db, SETTINGS, "c", "forged", threads_http())
    state = parse_qs(urlparse(threads.start_login(db, SETTINGS)).query)["state"][0]
    threads.finish_login(db, SETTINGS, "code1#_", state, threads_http(seen))
    assert seen[0][2]["code"] == ["code1"] and seen[0][2]["client_secret"] == ["tsec"]  # Threads adds "#_"
    assert seen[1][2] == {"grant_type": "th_exchange_token", "client_secret": "tsec", "access_token": "short"}
    assert threads.status(db) == {"state": "ready"} and "username" not in get_secret(db, threads.SECRET)
    assert threads.names(db, threads_http()) == {"name": "achados"}  # read live, not stored
    assert threads.account(db) == ("77", "long")


def test_no_login_and_an_expired_login_read_clearly(db):
    assert threads.status(db) == {"state": "not_connected"} and threads.names(db) == {"name": None}
    _connect(db, expires=time.time() - 1)
    assert threads.status(db) == {"state": "expired"} and not threads.ready(db)
    with pytest.raises(threads.ThreadsError, match="connect it again"):
        threads.account(db)


def test_a_token_a_week_old_is_renewed_a_fresh_one_is_not(db):
    seen = []
    _connect(db)
    threads.renew(db, threads_http(seen))
    assert seen == [] and get_secret(db, threads.SECRET)["access_token"] == "lt"
    _connect(db, issued=time.time() - 8 * DAY)
    assert threads.account(db, threads_http(seen)) == ("77", "renewed")
    assert seen[0][2] == {"grant_type": "th_refresh_token", "access_token": "lt"}
    assert get_secret(db, threads.SECRET)["issued_at"] > time.time() - 60


def test_a_failed_renewal_leaves_the_login_as_it_was(db):
    _connect(db, issued=time.time() - 8 * DAY)
    threads.renew(db, httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(400, json={"error": {"message": "x"}}))))
    assert get_secret(db, threads.SECRET)["access_token"] == "lt"


# --- Publisher --------------------------------------------------------------------------------------

class API:
    """A fake Threads API: containers finish after `polls` status checks."""

    def __init__(self, polls=1, status="FINISHED"):
        self.calls, self.polls, self.status, self.n = [], polls, status, 0

    def __call__(self, req):
        form = parse_qs(req.content.decode()) if req.method == "POST" else dict(req.url.params)
        self.calls.append((req.method, req.url.path, form))
        if req.url.path.endswith("/threads"):
            self.n += 1
            return httpx.Response(200, json={"id": f"c{self.n}"})
        if req.url.path.endswith("/threads_publish"):
            return httpx.Response(200, json={"id": "th_post_1"})
        self.polls -= 1
        return httpx.Response(200, json={"status": "IN_PROGRESS" if self.polls > 0 else self.status})


def _pub(handler, enabled=True):
    return ThreadsPublisher(lambda: ("77", "tok"), enabled, lambda p: f"https://achados.example/m/{p.name}",
                            client=httpx.Client(transport=httpx.MockTransport(handler)), sleep=lambda s: None)


def _creates(api):
    return [c[2] for c in api.calls if c[1].endswith("/threads")]


def test_a_video_is_posted_after_processing(tmp_path):
    v = tmp_path / "v.mp4"
    v.write_bytes(b"\x00")
    api = API(polls=3)
    assert _pub(api).publish("Legenda", "https://img", files=[("video", v, "video/mp4")]) == "th_post_1"
    create = _creates(api)[0]
    assert create["media_type"] == ["VIDEO"] and create["video_url"] == ["https://achados.example/m/v.mp4"]
    assert create["text"] == ["Legenda"] and create["access_token"] == ["tok"]
    assert [c[0] for c in api.calls].count("GET") == 3 and api.calls[-1][2]["creation_id"] == ["c1"]
    assert api.calls[-1][1] == "/v1.0/77/threads_publish"


def test_photos_become_a_carousel(tmp_path):
    files = []
    for name in ("a.jpg", "b.png"):
        (tmp_path / name).write_bytes(b"\x00")
        files.append(("image", tmp_path / name, "image/png" if name.endswith("png") else "image/jpeg"))
    api = API()
    _pub(api).publish("Legenda", None, files=files)
    creates = _creates(api)
    assert creates[0]["is_carousel_item"] == ["true"] and creates[0]["media_type"] == ["IMAGE"] and "text" not in creates[0]
    assert creates[2]["media_type"] == ["CAROUSEL"] and creates[2]["children"] == ["c1,c2"]


def test_product_photo_and_text_with_a_link_preview():
    api = API()
    _pub(api).publish("Legenda", "https://cf.shopee.com.br/file/abc")
    assert _creates(api)[0]["image_url"] == ["https://cf.shopee.com.br/file/abc"]
    api = API()
    _pub(api).publish("Texto", None, link="https://l.example/x")
    create = _creates(api)[0]
    assert create["media_type"] == ["TEXT"] and create["link_attachment"] == ["https://l.example/x"]


def test_unusable_files_skip_and_dry_run_calls_nothing(tmp_path):
    w = tmp_path / "v.webm"
    w.write_bytes(b"\x00")
    with pytest.raises(SkipChannel):
        _pub(API()).publish("x", None, files=[("video", w, "video/webm")])
    api = API()
    assert _pub(api, enabled=False).publish("x", "https://img").startswith("dry-run-") and api.calls == []


def test_processing_errors_and_a_revoked_login_surface():
    with pytest.raises(RuntimeError, match="processing error"):
        _pub(API(status="ERROR")).publish("x", "https://img")
    revoked = lambda r: httpx.Response(400, json={"error": {"code": 190, "message": "Invalid OAuth access token"}})
    with pytest.raises(RuntimeError, match="connect Threads again"):
        _pub(revoked).publish("x", "https://img")


def test_threads_rate_limits_read_plainly():
    with pytest.raises(RuntimeError, match="rate limit"):
        _pub(lambda r: httpx.Response(400, json={"error": {"code": 17, "message": "User request limit reached"}})).publish(
            "x", "https://img")


# --- Wiring -----------------------------------------------------------------------------------------

def test_context_adds_threads_only_when_connected_and_switched_on(db):
    s = Settings(threads_app_id="tapp", threads_app_secret="tsec")
    assert "threads" not in make_context(s, db).publishers
    _connect(db)
    assert make_context(s, db).publishers["threads"].enabled is False  # sample data never goes public
    integrations.set_enabled(db, "threads", False)
    assert "threads" not in make_context(s, db).publishers


def test_status_api_and_disconnect(client, db):
    _connect(db)
    client.app.dependency_overrides[integrations_http] = threads_http
    body = client.get("/api/integrations").json()["threads"]
    assert body["state"] == "ready" and body["name"] == "achados" and "lt" not in str(body.values())
    assert body["supported"] == ["video", "carousel", "photo", "text"]
    assert client.get("/api/threads/callback?code=x&state=forged", follow_redirects=False).headers["location"].endswith("threads=failed#threads")
    client.post("/api/threads/disconnect")
    assert client.get("/api/integrations").json()["threads"]["state"] == "not_connected"
