"""TikTok: the inbox and Upload-Post publishers, login and token renewal, the mode switch."""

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
from app.publishers.tiktok import CHUNK, TikTokInboxPublisher, UploadPostPublisher, chunk_plan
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
    with pytest.raises(SkipChannel):
        UploadPostPublisher("k", "u", True).publish("x", None, files=None)


def test_upload_post_video_and_photos(tmp_path):
    seen = []

    def handler(req):
        seen.append((req.url.path, req.headers["authorization"], req.content))
        return httpx.Response(200, json={"success": True, "request_id": "req_9"})

    v, a = tmp_path / "v.mp4", tmp_path / "a.jpg"
    v.write_bytes(MP4)
    a.write_bytes(JPG)
    pub = UploadPostPublisher("KEY", "perfil", True, client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert pub.publish("Legenda\ncom quebra #publi", None, files=[("video", v, "video/mp4")], title="T") == "req_9"
    path, auth, body = seen[-1]
    assert path == "/api/upload" and auth == "Apikey KEY"
    for part in (b'name="platform[]"', b"tiktok", b'name="brand_content_toggle"', b"Legenda com quebra #publi", b'name="video"'):
        assert part in body
    pub.publish("Desc", None, files=[("image", a, "image/jpeg")], title="Título")
    path, _, body = seen[-1]
    assert path == "/api/upload_photos" and b'name="photos[]"' in body and b'name="auto_add_music"' in body


def test_upload_post_errors_surface():
    def handler(req):
        return httpx.Response(403, json={"success": False, "message": "TikTok needs a paid plan"})

    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as d:
        v = Path(d) / "v.mp4"
        v.write_bytes(MP4)
        pub = UploadPostPublisher("K", "u", True, client=httpx.Client(transport=httpx.MockTransport(handler)))
        with pytest.raises(RuntimeError, match="paid plan"):
            pub.publish("x", None, files=[("video", v, "video/mp4")])


def test_login_state_is_checked_and_tokens_saved(session):
    url = tiktok.start_login(session, SETTINGS)
    q = parse_qs(urlparse(url).query)
    assert q["client_key"] == ["ck"] and q["redirect_uri"] == ["https://hub.example/api/tiktok/callback"]
    assert "video.upload" in q["scope"][0]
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
    body = client.put("/api/settings/tiktok", json={"mode": "upload_post"}).json()
    assert body["mode"] == "upload_post" and "access_token" not in json.dumps(body)
    assert client.get("/api/tiktok/callback?code=x&state=forged", follow_redirects=False).headers["location"].endswith("tiktok=failed#tiktok")


def test_context_picks_the_tiktok_publisher_by_mode(session):
    tiktok.set_mode(session, "upload_post")
    s = Settings(upload_post_api_key="k", upload_post_user="u", publish_enabled=True)
    assert isinstance(make_context(s, session).publishers["tiktok"], UploadPostPublisher)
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
