"""Instagram: login and token renewal, the publisher (Reel, carousel, single photo), wiring."""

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

SETTINGS = Settings(instagram_app_id="app", instagram_app_secret="sec", hub_url="https://hub.example")
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 50


def _connect(session, issued_ago=0):
    now = time.time()
    session.add(Setting(key="instagram_tokens", value={"access_token": "lt", "issued_at": now - issued_ago,
                                                       "expires_at": now + 50 * 86400, "user_id": "17841",
                                                       "username": "achados"}))
    session.commit()


def test_login_swaps_the_code_for_a_long_lived_token(session):
    url = instagram.start_login(session, SETTINGS)
    q = parse_qs(urlparse(url).query)
    assert q["client_id"] == ["app"] and "instagram_business_content_publish" in q["scope"][0]
    assert q["redirect_uri"] == ["https://hub.example/api/instagram/callback"]
    seen = []

    def handler(req):
        seen.append((req.method, req.url.host, req.url.path, req.content, dict(req.url.params)))
        if req.url.host == "api.instagram.com":
            return httpx.Response(200, json={"data": [{"access_token": "st", "user_id": 1, "permissions": "x"}]})
        if req.url.path == "/access_token":
            return httpx.Response(200, json={"access_token": "lt", "token_type": "bearer", "expires_in": 5184000})
        return httpx.Response(200, json={"user_id": "17841", "username": "achados", "id": "1"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with pytest.raises(instagram.InstagramError, match="doesn't match"):
        instagram.finish_login(session, SETTINGS, "c", "forged", client)
    state = parse_qs(urlparse(instagram.start_login(session, SETTINGS)).query)["state"][0]
    instagram.finish_login(session, SETTINGS, "code123#_", state, client)
    code_form = parse_qs(seen[0][3].decode())
    assert code_form["code"] == ["code123"] and code_form["grant_type"] == ["authorization_code"]
    assert seen[1][4] == {"grant_type": "ig_exchange_token", "client_secret": "sec", "access_token": "st"}
    assert instagram.connection(session) | {"expires_at": None} == {"connected": True, "username": "achados", "expires_at": None}
    assert instagram.user_id(session) == "17841" and instagram.access_token(session) == "lt"


def test_token_renews_once_a_day_old_and_keeps_working_if_renewal_fails(session):
    _connect(session, issued_ago=2 * 86400)
    ok = httpx.Client(transport=httpx.MockTransport(
        lambda r: httpx.Response(200, json={"access_token": "lt2", "expires_in": 5184000})))
    assert instagram.access_token(session, ok) == "lt2"
    assert session.get(Setting, "instagram_tokens").value["user_id"] == "17841"  # account kept
    session.get(Setting, "instagram_tokens").value = {**session.get(Setting, "instagram_tokens").value,
                                                      "issued_at": time.time() - 2 * 86400}
    session.commit()
    down = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500, json={"error": {"message": "x"}})))
    assert instagram.access_token(session, down) == "lt2"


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
    s = Settings(instagram_app_id="app", instagram_app_secret="sec", publish_enabled=True)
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
