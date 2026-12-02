"""Instagram: Unified Login, the publisher (Reel, carousel, single photo), wiring."""

import time
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from app.config import Settings
from app.models import Setting
from app.publishers.base import SkipChannel
from app.publishers.instagram import InstagramPublisher
from app.scheduler import make_context
from app.services import instagram, integrations

SETTINGS = Settings(instagram_app_id="app", instagram_app_secret="sec", instagram_config_id="cfg", hub_url="https://hub.example")
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 50


def _connect(session, expires_at=None):
    session.add(Setting(key="instagram_tokens", value={"access_token": "lt", "expires_at": expires_at,
                                                       "user_id": "17841", "username": "achados"}))
    session.commit()


def test_login_uses_the_config_and_keeps_the_shared_account(session):
    url = instagram.start_login(session, SETTINGS)
    q = parse_qs(urlparse(url).query)
    assert url.startswith("https://www.facebook.com/dialog/oauth?") and q["prompt"] == ["login"]
    assert q["client_id"] == ["app"] and q["config_id"] == ["cfg"] and q["response_type"] == ["code"]
    assert q["redirect_uri"] == ["https://hub.example/api/instagram/callback"]
    seen = []

    def handler(req):
        seen.append((req.url.path, dict(req.url.params)))
        if req.url.path.endswith("/oauth/access_token"):
            return httpx.Response(200, json={"access_token": "suat", "token_type": "bearer"})
        return httpx.Response(200, json={"data": [{"id": "17841", "username": "achados"}]})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with pytest.raises(instagram.InstagramError, match="doesn't match"):
        instagram.finish_login(session, SETTINGS, "c", "forged", client)
    state = parse_qs(urlparse(instagram.start_login(session, SETTINGS)).query)["state"][0]
    instagram.finish_login(session, SETTINGS, "code123", state, client)
    assert seen[0][1] | {} == {"client_id": "app", "client_secret": "sec", "code": "code123",
                               "redirect_uri": "https://hub.example/api/instagram/callback"}
    assert seen[1][0] == "/v27.0/me/assigned_instagram_accounts"
    assert instagram.connection(session) == {"connected": True, "username": "achados", "expires_at": None}
    assert instagram.user_id(session) == "17841" and instagram.access_token(session) == "suat"


def test_login_without_a_shared_account_fails_clearly(session):
    def handler(req):
        if req.url.path.endswith("/oauth/access_token"):
            return httpx.Response(200, json={"access_token": "suat"})
        return httpx.Response(200, json={"data": []})

    state = parse_qs(urlparse(instagram.start_login(session, SETTINGS)).query)["state"][0]
    with pytest.raises(instagram.InstagramError, match="no Instagram account"):
        instagram.finish_login(session, SETTINGS, "c", state, httpx.Client(transport=httpx.MockTransport(handler)))
    assert not instagram.connection(session)["connected"]


def test_an_expiring_token_reads_as_disconnected_once_expired(session):
    _connect(session, expires_at=time.time() - 1)
    assert not instagram.connection(session)["connected"]
    with pytest.raises(instagram.InstagramError, match="expired"):
        instagram.access_token(session)


def _publisher(handler, enabled=True):
    return InstagramPublisher(lambda: "tok", "17841", enabled, lambda p: f"https://achados.example/m/{p.name}",
                              client=httpx.Client(transport=httpx.MockTransport(handler)), sleep=lambda s: None)


class Graph:
    """A fake Graph API: containers finish after `polls` status checks."""

    def __init__(self, polls=1, status="FINISHED"):
        self.calls, self.polls, self.status, self.n = [], polls, status, 0

    def __call__(self, req):
        form = parse_qs(req.content.decode()) if req.method == "POST" else dict(req.url.params)
        self.calls.append((req.method, req.url.path, form))
        if req.url.path.endswith("/media"):
            self.n += 1
            return httpx.Response(200, json={"id": f"c{self.n}"})
        if req.url.path.endswith("/media_publish"):
            return httpx.Response(200, json={"id": "ig_media_1"})
        self.polls -= 1
        return httpx.Response(200, json={"status_code": "IN_PROGRESS" if self.polls > 0 else self.status})


def test_a_video_goes_out_as_a_reel_after_processing(tmp_path):
    v = tmp_path / "v.mp4"
    v.write_bytes(b"\x00" * 10)
    g = Graph(polls=3)
    assert _publisher(g).publish("Legenda", "https://img", files=[("video", v, "video/mp4")]) == "ig_media_1"
    create = g.calls[0][2]
    assert create["media_type"] == ["REELS"] and create["video_url"] == ["https://achados.example/m/v.mp4"]
    assert create["caption"] == ["Legenda"] and create["access_token"] == ["tok"]
    assert [c[0] for c in g.calls].count("GET") == 3 and g.calls[-1][2]["creation_id"] == ["c1"]


def test_several_photos_become_a_carousel_and_png_is_left_out(tmp_path):
    files = []
    for name, ctype in (("a.jpg", "image/jpeg"), ("b.jpg", "image/jpeg"), ("c.png", "image/png")):
        (tmp_path / name).write_bytes(JPG)
        files.append(("image", tmp_path / name, ctype))
    g = Graph()
    _publisher(g).publish("Legenda", None, files=files)
    creates = [c[2] for c in g.calls if c[1].endswith("/media")]
    assert len(creates) == 3 and creates[0]["is_carousel_item"] == ["true"] and "caption" not in creates[0]
    assert creates[2]["media_type"] == ["CAROUSEL"] and creates[2]["children"] == ["c1,c2"]


def test_without_own_media_the_product_photo_is_posted():
    g = Graph()
    _publisher(g).publish("x" * 3000, "https://cf.shopee.com.br/file/abc")
    create = g.calls[0][2]
    assert create["image_url"] == ["https://cf.shopee.com.br/file/abc"] and len(create["caption"][0]) == 2200


def test_nothing_to_post_skips_and_dry_run_calls_nothing():
    with pytest.raises(SkipChannel):
        _publisher(Graph()).publish("x", None, files=[])
    g = Graph()
    assert _publisher(g, enabled=False).publish("x", "https://img").startswith("dry-run-") and g.calls == []


def test_processing_errors_and_graph_errors_surface(tmp_path):
    v = tmp_path / "v.mp4"
    v.write_bytes(b"\x00")
    with pytest.raises(RuntimeError, match="processing error"):
        _publisher(Graph(status="ERROR")).publish("x", None, files=[("video", v, "video/mp4")])
    bad = lambda r: httpx.Response(400, json={"error": {"message": "Invalid parameter", "error_user_msg": "Imagem inválida"}})
    with pytest.raises(RuntimeError, match="Imagem inválida"):
        _publisher(bad).publish("x", "https://img")


def test_context_adds_instagram_only_when_connected_and_switched_on(session):
    s = Settings(instagram_app_id="app", instagram_app_secret="sec", instagram_config_id="cfg", publish_enabled=True)
    assert "instagram" not in make_context(s, session).publishers
    _connect(session)
    pub = make_context(s, session).publishers["instagram"]
    assert pub.user_id == "17841" and pub.enabled is False  # sample data never goes public
    integrations.set_enabled(session, "instagram", False)
    assert "instagram" not in make_context(s, session).publishers


def test_status_lists_instagram_without_secrets(client, session):
    _connect(session)
    body = client.get("/api/integrations").json()["instagram"]
    assert body["connected"] and body["username"] == "achados" and "lt" not in str(body.values())
    assert client.get("/api/instagram/callback?code=x&state=forged", follow_redirects=False).headers["location"].endswith("instagram=failed#instagram")
