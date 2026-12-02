"""YouTube Shorts: Google login (with renewal), the resumable-upload publisher, wiring."""

import json
import time
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from app.config import Settings
from app.models import Setting
from app.publishers.base import SkipChannel
from app.publishers.youtube import YouTubePublisher
from app.scheduler import make_context
from app.services import integrations, youtube

SETTINGS = Settings(youtube_client_id="cid", youtube_client_secret="csec", hub_url="https://hub.example")


def _connect(session, expires_at=None, refresh="secret-rt"):
    session.add(Setting(key="youtube_tokens", value={
        "access_token": "at", "refresh_token": refresh, "expires_at": expires_at or time.time() + 3600,
        "channel_id": "UC1", "channel_title": "Achados"}))
    session.commit()


def test_login_asks_for_offline_access_and_keeps_the_channel(session):
    url = youtube.start_login(session, SETTINGS)
    q = parse_qs(urlparse(url).query)
    assert url.startswith("https://accounts.google.com/o/oauth2/v2/auth?")
    assert q["access_type"] == ["offline"] and q["prompt"] == ["consent"] and q["client_id"] == ["cid"]
    assert "youtube.upload" in q["scope"][0] and q["redirect_uri"] == ["https://hub.example/api/youtube/callback"]
    seen = []

    def handler(req):
        seen.append(req)
        if req.url.host == "oauth2.googleapis.com":
            return httpx.Response(200, json={"access_token": "at1", "refresh_token": "rt1", "expires_in": 3599})
        return httpx.Response(200, json={"items": [{"id": "UC1", "snippet": {"title": "Achados"}}]})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with pytest.raises(youtube.YouTubeError, match="doesn't match"):
        youtube.finish_login(session, SETTINGS, "c", "forged", client)
    state = parse_qs(urlparse(youtube.start_login(session, SETTINGS)).query)["state"][0]
    youtube.finish_login(session, SETTINGS, "code1", state, client)
    form = parse_qs(seen[0].content.decode())
    assert form["code"] == ["code1"] and form["grant_type"] == ["authorization_code"] and form["client_secret"] == ["csec"]
    assert seen[1].headers["authorization"] == "Bearer at1"
    assert youtube.connection(session) == {"connected": True, "channel": "Achados"}
    assert youtube.access_token(session, SETTINGS) == "at1"


def test_an_account_without_a_channel_fails_clearly(session):
    def handler(req):
        if req.url.host == "oauth2.googleapis.com":
            return httpx.Response(200, json={"access_token": "a", "refresh_token": "r", "expires_in": 3599})
        return httpx.Response(200, json={"items": []})

    state = parse_qs(urlparse(youtube.start_login(session, SETTINGS)).query)["state"][0]
    with pytest.raises(youtube.YouTubeError, match="no YouTube channel"):
        youtube.finish_login(session, SETTINGS, "c", state, httpx.Client(transport=httpx.MockTransport(handler)))
    assert not youtube.connection(session)["connected"]


def test_renewal_keeps_the_refresh_token_google_leaves_out(session):
    _connect(session, expires_at=time.time() - 1)
    client = httpx.Client(transport=httpx.MockTransport(
        lambda r: httpx.Response(200, json={"access_token": "new", "expires_in": 3599})))
    assert youtube.access_token(session, SETTINGS, client) == "new"
    assert session.get(Setting, "youtube_tokens").value["refresh_token"] == "secret-rt"


def test_a_revoked_or_expired_login_disconnects(session):
    _connect(session, expires_at=time.time() - 1)
    client = httpx.Client(transport=httpx.MockTransport(
        lambda r: httpx.Response(400, json={"error": "invalid_grant", "error_description": "Token has been expired or revoked."})))
    with pytest.raises(youtube.YouTubeError, match="connect it again"):
        youtube.access_token(session, SETTINGS, client)
    assert not youtube.connection(session)["connected"]


class Upload:
    """A fake YouTube upload endpoint: the init call returns a session URL, the PUT stores the video."""

    def __init__(self, init_status=200, init_body=None):
        self.calls, self.init_status, self.init_body = [], init_status, init_body

    def __call__(self, req):
        self.calls.append(req)
        if req.method == "POST":
            if self.init_status != 200:
                return httpx.Response(self.init_status, json=self.init_body)
            return httpx.Response(200, headers={"Location": "https://upload.example/session1"})
        return httpx.Response(201, json={"id": "yt_vid_1"})


def _publisher(handler, enabled=True):
    return YouTubePublisher(lambda: "tok", enabled, client=httpx.Client(transport=httpx.MockTransport(handler)))


def test_a_video_uploads_public_with_a_clean_title_and_description(tmp_path):
    v = tmp_path / "v.mp4"
    v.write_bytes(b"\x00" * 1000)
    up = Upload()
    assert _publisher(up).publish("Descrição <b> 🛍️" + "é" * 3000, None, files=[("video", v, "video/mp4")],
                                  title="Achado <incrível> " + "x" * 200) == "yt_vid_1"
    init, put = up.calls
    assert init.url.params["uploadType"] == "resumable" and init.headers["authorization"] == "Bearer tok"
    assert init.headers["x-upload-content-length"] == "1000" and init.headers["x-upload-content-type"] == "video/mp4"
    body = json.loads(init.content)
    snippet, status = body["snippet"], body["status"]
    assert "<" not in snippet["title"] + snippet["description"] and ">" not in snippet["title"] + snippet["description"]
    assert len(snippet["title"]) == 100 and snippet["title"].startswith("Achado incrível")
    assert len(snippet["description"].encode()) <= 5000
    assert status == {"privacyStatus": "public", "selfDeclaredMadeForKids": False}
    assert body["paidProductPlacementDetails"] == {"hasPaidProductPlacement": True}
    assert "paidProductPlacementDetails" in init.url.params["part"]
    assert str(put.url) == "https://upload.example/session1" and put.content == b"\x00" * 1000


def test_no_title_falls_back_to_the_text(tmp_path):
    v = tmp_path / "v.webm"
    v.write_bytes(b"\x00")
    up = Upload()
    _publisher(up).publish("Fone bluetooth\n\nmais texto", None, files=[("video", v, "video/webm")], title="  ")
    assert json.loads(up.calls[0].content)["snippet"]["title"] == "Fone bluetooth"


def test_no_video_skips_and_dry_run_calls_nothing(tmp_path):
    with pytest.raises(SkipChannel):
        _publisher(Upload()).publish("x", "https://img", files=[])
    v = tmp_path / "v.mp4"
    v.write_bytes(b"\x00")
    up = Upload()
    assert _publisher(up, enabled=False).publish("x", None, files=[("video", v, "video/mp4")]).startswith("dry-run-")
    assert up.calls == []


def test_quota_errors_read_plainly(tmp_path):
    v = tmp_path / "v.mp4"
    v.write_bytes(b"\x00")
    up = Upload(403, {"error": {"code": 403, "message": "quota", "errors": [{"reason": "quotaExceeded"}]}})
    with pytest.raises(RuntimeError, match="daily upload quota"):
        _publisher(up).publish("x", None, files=[("video", v, "video/mp4")])


def test_context_adds_youtube_only_when_connected_and_switched_on(session):
    s = Settings(youtube_client_id="cid", youtube_client_secret="csec", publish_enabled=True)
    assert "youtube" not in make_context(s, session).publishers
    _connect(session)
    assert make_context(s, session).publishers["youtube"].enabled is False  # sample data never goes public
    integrations.set_enabled(session, "youtube", False)
    assert "youtube" not in make_context(s, session).publishers


def test_status_lists_youtube_without_secrets(client, session):
    _connect(session)
    body = client.get("/api/integrations").json()["youtube"]
    assert body["connected"] and body["channel"] == "Achados" and "secret-rt" not in str(body.values())
    assert client.get("/api/youtube/callback?code=x&state=forged", follow_redirects=False).headers["location"].endswith("youtube=failed#youtube")
