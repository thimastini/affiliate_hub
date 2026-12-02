"""TikTok: the direct (private) and inbox publisher, login and token renewal, the mode switch."""

import json
import time
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from sqlalchemy import select

from app.config import Settings
from app.connectors.fixture import FixtureConnector
from app.jobs.publishing import publish_due
from app.models import Draft, Post
from app.publishers.base import SkipChannel
from app.publishers.tiktok import CHUNK, TikTokInboxPublisher, chunk_plan
from app.scheduler import make_context
from app.services import tiktok
from app.services.drafts import approve_draft
from tests.test_publishing import NOW, RecordingPublisher, drafts  # noqa: F401  (fixture)

MP4 = b"\x00\x00\x00\x18ftypisom" + b"\x00" * 100
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 50
SETTINGS = Settings(tiktok_client_key="ck", tiktok_client_secret="cs", hub_url="https://hub.example")


def test_chunk_plan_follows_tiktok_rules():
    assert chunk_plan(3_000_000) == (3_000_000, 1)  # under 5 MB: whole
    size, count = chunk_plan(50_000_123)
    assert size == CHUNK and count == 50_000_123 // CHUNK  # rounded down; the last chunk takes the rest
    assert 50_000_123 - size * (count - 1) <= 128 * 1024 * 1024


def test_inbox_video_is_initialised_then_uploaded_in_ranges(tmp_path):
    calls = []

    def handler(req):
        calls.append((req.method, req.url.path, dict(req.headers), req.content))
        if req.method == "POST":
            return httpx.Response(200, json={"data": {"publish_id": "v_inbox_1", "upload_url": "https://up.example/u"},
                                             "error": {"code": "ok"}})
        return httpx.Response(201)

    v = tmp_path / "v.mp4"
    v.write_bytes(MP4)
    pub = TikTokInboxPublisher(lambda: "tok", True, lambda p: None, client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert pub.publish("Legenda", None, files=[("video", v, "video/mp4")], title="T") == "v_inbox_1"
    init, put = calls
    assert init[1] == "/v2/post/publish/inbox/video/init/" and init[2]["authorization"] == "Bearer tok"
    assert json.loads(init[3])["source_info"] == {"source": "FILE_UPLOAD", "video_size": len(MP4), "chunk_size": len(MP4), "total_chunk_count": 1}
    assert put[0] == "PUT" and put[2]["content-range"] == f"bytes 0-{len(MP4) - 1}/{len(MP4)}"


def test_inbox_photos_go_by_public_url_as_a_draft(tmp_path):
    seen = {}

    def handler(req):
        seen["path"], seen["body"] = req.url.path, json.loads(req.content)
        return httpx.Response(200, json={"data": {"publish_id": "p_1"}, "error": {"code": "ok"}})

    a = tmp_path / "a.jpg"
    a.write_bytes(JPG)
    pub = TikTokInboxPublisher(lambda: "tok", True, lambda p: f"https://achados.example/m/{p.name}",
                               client=httpx.Client(transport=httpx.MockTransport(handler)))
    pub.publish("linha 1\n\nlinha 2", None, files=[("image", a, "image/jpeg")], title="Título")
    b = seen["body"]
    assert seen["path"] == "/v2/post/publish/content/init/" and b["post_mode"] == "MEDIA_UPLOAD" and b["media_type"] == "PHOTO"
    assert b["source_info"]["photo_images"] == ["https://achados.example/m/a.jpg"]
    assert b["post_info"]["description"] == "linha 1 linha 2"  # TikTok drops line breaks


def test_drafts_without_media_skip_tiktok(tmp_path):
    pub = TikTokInboxPublisher(lambda: "tok", True, lambda p: None)
    with pytest.raises(SkipChannel):
        pub.publish("x", "https://img", files=[])
    a = tmp_path / "a.jpg"
    a.write_bytes(JPG)
    with pytest.raises(SkipChannel, match="public address"):
        pub.publish("x", None, files=[("image", a, "image/jpeg")])


def _direct(handler, photo_url=lambda p: None):
    return TikTokInboxPublisher(lambda: "tok", True, photo_url, direct=True,
                                client=httpx.Client(transport=httpx.MockTransport(handler)))


def _creator(options):
    return httpx.Response(200, json={"data": {"privacy_level_options": options}, "error": {"code": "ok"}})


def test_direct_video_posts_privately(tmp_path):
    calls = []

    def handler(req):
        calls.append((req.method, req.url.path, req.content))
        if req.url.path.endswith("creator_info/query/"):
            return _creator(["PUBLIC_TO_EVERYONE", "SELF_ONLY"])
        if req.method == "POST":
            return httpx.Response(200, json={"data": {"publish_id": "v_d", "upload_url": "https://up.example/u"},
                                             "error": {"code": "ok"}})
        return httpx.Response(201)

    v = tmp_path / "v.mp4"
    v.write_bytes(MP4)
    assert _direct(handler).publish("Legenda\nlinha", None, files=[("video", v, "video/mp4")]) == "v_d"
    paths = [c[1] for c in calls]
    assert paths[:2] == ["/v2/post/publish/creator_info/query/", "/v2/post/publish/video/init/"]
    info = json.loads(calls[1][2])["post_info"]
    assert info["privacy_level"] == "SELF_ONLY" and info["title"] == "Legenda linha"
    assert info["brand_content_toggle"] is False and info["brand_organic_toggle"] is False


def test_direct_photos_post_privately(tmp_path):
    seen = {}

    def handler(req):
        if req.url.path.endswith("creator_info/query/"):
            return _creator(["SELF_ONLY"])
        seen["body"] = json.loads(req.content)
        return httpx.Response(200, json={"data": {"publish_id": "p_d"}, "error": {"code": "ok"}})

    a = tmp_path / "a.jpg"
    a.write_bytes(JPG)
    _direct(handler, lambda p: f"https://achados.example/m/{p.name}").publish("x", None, files=[("image", a, "image/jpeg")], title="T")
    b = seen["body"]
    assert b["post_mode"] == "DIRECT_POST" and b["post_info"]["privacy_level"] == "SELF_ONLY"


def test_direct_fails_when_the_account_cant_post_privately(tmp_path):
    v = tmp_path / "v.mp4"
    v.write_bytes(MP4)
    with pytest.raises(RuntimeError, match="private"):
        _direct(lambda req: _creator(["PUBLIC_TO_EVERYONE"])).publish("x", None, files=[("video", v, "video/mp4")])


def test_login_state_is_checked_and_tokens_saved(session):
    url = tiktok.start_login(session, SETTINGS)
    q = parse_qs(urlparse(url).query)
    assert q["client_key"] == ["ck"] and q["redirect_uri"] == ["https://hub.example/api/tiktok/callback"]
    assert "video.upload" in q["scope"][0] and "video.publish" in q["scope"][0]
    ok = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={
        "access_token": "a1", "refresh_token": "r1", "expires_in": 7200, "refresh_expires_in": 15552000, "open_id": "o"})))
    with pytest.raises(tiktok.TikTokError, match="doesn't match"):
        tiktok.finish_login(session, SETTINGS, "code", "forged", ok)
    url = tiktok.start_login(session, SETTINGS)
    tiktok.finish_login(session, SETTINGS, "code", parse_qs(urlparse(url).query)["state"][0], ok)
    assert tiktok.access_token(session, SETTINGS) == "a1" and tiktok.connection(session)["connected"]


def test_access_token_renews_and_keeps_the_new_refresh_token(session):
    from app.models import Setting

    session.add(Setting(key="tiktok_tokens", value={"access_token": "old", "refresh_token": "r1",
                                                    "expires_at": time.time() + 60, "refresh_expires_at": time.time() + 1000}))
    session.commit()
    seen = {}

    def handler(req):
        seen["form"] = parse_qs(req.content.decode())
        return httpx.Response(200, json={"access_token": "new", "refresh_token": "r2", "expires_in": 7200,
                                         "refresh_expires_in": 15552000})

    assert tiktok.access_token(session, SETTINGS, httpx.Client(transport=httpx.MockTransport(handler))) == "new"
    assert seen["form"]["grant_type"] == ["refresh_token"] and seen["form"]["refresh_token"] == ["r1"]
    assert session.get(Setting, "tiktok_tokens").value["refresh_token"] == "r2"


def test_mode_switch_and_status_never_leak_tokens(client, session):
    assert client.put("/api/settings/tiktok", json={"mode": "nope"}).status_code == 422
    assert client.put("/api/settings/tiktok", json={"mode": "upload_post"}).status_code == 422  # third party removed
    body = client.put("/api/settings/tiktok", json={"mode": "inbox"}).json()
    assert body["mode"] == "inbox" and "access_token" not in json.dumps(body)
    assert client.get("/api/tiktok/callback?code=x&state=forged", follow_redirects=False).headers["location"].endswith("tiktok=failed#tiktok")


def test_context_picks_the_tiktok_publisher_by_mode(session):
    from app.models import Setting

    session.add(Setting(key="tiktok_tokens", value={"access_token": "a", "refresh_token": "r",
                                                    "expires_at": time.time() + 7200, "refresh_expires_at": time.time() + 9999}))
    session.commit()
    s = Settings(tiktok_client_key="ck", tiktok_client_secret="cs", publish_enabled=True)
    tiktok.set_mode(session, "direct")
    assert make_context(s, session).publishers["tiktok"].direct is True
    tiktok.set_mode(session, "inbox")
    assert make_context(s, session).publishers["tiktok"].direct is False
    tiktok.set_mode(session, "off")
    assert "tiktok" not in make_context(s, session).publishers


class FakeTikTok(RecordingPublisher):
    channel, channel_code = "tiktok", "tt"

    def publish(self, text, image_url, files=None, **_):
        raise SkipChannel("no media")


def test_a_skipped_channel_is_not_a_failure(session, drafts):  # noqa: F811
    approve_draft(session, drafts[0].id, when=NOW - timedelta(minutes=5))
    tg = RecordingPublisher()
    assert publish_due(session, FixtureConnector(), {"telegram": tg, "tiktok": FakeTikTok()}, NOW) == 1
    assert session.get(Draft, drafts[0].id).status == "published"
    assert [p.channel for p in session.scalars(select(Post))] == ["telegram"]


def test_a_legacy_upload_post_mode_reads_as_direct(session):
    from app.models import Setting

    session.add(Setting(key="tiktok", value={"enabled": True, "mode": "upload_post"}))
    session.commit()
    assert tiktok.mode(session) == "direct"


def test_a_public_account_gets_a_clear_message(tmp_path):
    def handler(req):
        if req.url.path.endswith("creator_info/query/"):
            return _creator(["PUBLIC_TO_EVERYONE", "SELF_ONLY"])
        return httpx.Response(403, json={"error": {"code": "unaudited_client_can_only_post_to_private_accounts",
                                                   "message": "Please review our integration guidelines"}})

    v = tmp_path / "v.mp4"
    v.write_bytes(MP4)
    with pytest.raises(RuntimeError, match="set your TikTok account to private"):
        _direct(handler).publish("x", None, files=[("video", v, "video/mp4")])
