"""Instagram and Facebook: one Meta login, what it got per channel, the publishers, wiring."""

import json
import time
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from app.api.integrations import get_http as integrations_http
from app.config import Settings
from app.publishers.base import SkipChannel
from app.publishers.facebook import FacebookPublisher
from app.publishers.instagram import InstagramPublisher
from app.scheduler import make_context
from app.services import integrations, meta
from app.store.users import get_secret, put_secret

SETTINGS = Settings(meta_app_id="app", meta_app_secret="sec", meta_config_id="cfg", hub_url="https://hub.example")
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 50
ALL = [{"scope": "instagram_content_publish"}, {"scope": "pages_manage_posts", "target_ids": ["555"]}]


def _connect(db, expires_at=None, instagram=True, facebook=True):
    put_secret(db, meta.SECRET, {
        "access_token": "lt", "expires_at": expires_at,
        "instagram": {"user_id": "17841", "can_publish": True} if instagram else None,
        "facebook": {"page_id": "555", "page_token": "pt", "can_publish": True} if facebook else None,
    })


def meta_http(scopes=ALL, ig=True, pages=True, seen=None):
    def handler(req):
        path = req.url.path
        if seen is not None:
            seen.append((path, dict(req.url.params)))
        if path.endswith("/oauth/access_token"):
            return httpx.Response(200, json={"access_token": "suat", "token_type": "bearer"})
        if path.endswith("/debug_token"):
            return httpx.Response(200, json={"data": {"granular_scopes": scopes}})
        if path.endswith("/assigned_instagram_accounts"):
            return httpx.Response(200, json={"data": [{"id": "17841", "username": "achados"}] if ig else []})
        if path.endswith("/me/accounts"):
            return httpx.Response(200, json={"data": [{"id": "555", "name": "Achados da Ana", "access_token": "pt"}] if pages else []})
        if path.endswith("/17841"):
            return httpx.Response(200, json={"id": "17841", "username": "achados"})
        if path.endswith("/555"):
            return httpx.Response(200, json={"id": "555", "name": "Achados da Ana", "access_token": "pt"})
        return httpx.Response(404, json={"error": {"message": "unexpected"}})
    return httpx.Client(transport=httpx.MockTransport(handler))


def _login(db, client):
    state = parse_qs(urlparse(meta.start_login(db, SETTINGS)).query)["state"][0]
    meta.finish_login(db, SETTINGS, "code123", state, client)


# --- One login, checked per channel ---------------------------------------------------------------

def test_login_url_uses_the_meta_config(db):
    q = parse_qs(urlparse(meta.start_login(db, SETTINGS)).query)
    assert q["client_id"] == ["app"] and q["config_id"] == ["cfg"] and q["prompt"] == ["login"]
    assert q["redirect_uri"] == ["https://hub.example/api/meta/callback"]
    with pytest.raises(meta.MetaError, match="META_APP_ID"):
        meta.start_login(db, Settings())


def test_one_login_connects_instagram_and_the_page(db):
    seen = []
    with pytest.raises(meta.MetaError, match="doesn't match"):
        meta.finish_login(db, SETTINGS, "c", "forged", meta_http())
    _login(db, meta_http(seen=seen))
    assert seen[0][1] == {"client_id": "app", "client_secret": "sec", "code": "code123",
                          "redirect_uri": "https://hub.example/api/meta/callback"}
    assert meta.channel_status(db, "instagram") == {"state": "ready"}
    assert meta.channel_status(db, "facebook") == {"state": "ready"}
    saved = get_secret(db, meta.SECRET)
    assert "username" not in saved["instagram"] and "name" not in saved["facebook"]  # names are read live
    assert meta.names(db, "instagram", meta_http()) == {"name": "achados"}
    assert meta.names(db, "facebook", meta_http()) == {"name": "Achados da Ana"}
    assert meta.instagram_account(db) == ("17841", "suat") and meta.facebook_page(db) == ("555", "pt")


def test_a_channel_not_picked_in_the_login_says_so(db):
    _login(db, meta_http(pages=False, scopes=[{"scope": "instagram_content_publish"}]))
    assert meta.channel_status(db, "instagram")["state"] == "ready"
    assert meta.channel_status(db, "facebook") == {"state": "missing"}
    assert meta.names(db, "facebook", meta_http()) == {"name": None}
    with pytest.raises(meta.MetaError, match="Page isn't connected"):
        meta.facebook_page(db)


def test_picked_without_permission_to_post_says_so(db):
    other_page = [{"scope": "instagram_basic"}, {"scope": "pages_manage_posts", "target_ids": ["999"]}]
    _login(db, meta_http(scopes=other_page))
    assert meta.channel_status(db, "instagram")["state"] == "no_permission"
    assert meta.channel_status(db, "facebook")["state"] == "no_permission"


def test_pages_come_from_the_permission_when_accounts_lists_none(db):
    _login(db, meta_http(pages=False))
    assert meta.facebook_page(db) == ("555", "pt")


def test_no_login_and_an_expired_login_read_clearly(db):
    assert meta.channel_status(db, "facebook")["state"] == "not_connected"
    _connect(db, expires_at=time.time() - 1)
    assert meta.channel_status(db, "instagram")["state"] == "expired"
    assert not meta.ready(db, "instagram")


# --- Instagram publisher ----------------------------------------------------------------------------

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



def test_meta_rate_limits_say_when_posting_works_again():
    usage = json.dumps({"1784": [{"type": "instagram", "call_count": 100, "estimated_time_to_regain_access": 12}]})
    throttled = lambda r: httpx.Response(400, headers={"X-Business-Use-Case-Usage": usage},
                                         json={"error": {"code": 80002, "message": "There have been too many calls"}})
    with pytest.raises(RuntimeError, match="rate limit.*12 min"):
        _publisher(throttled).publish("x", "https://img")
    app_limit = lambda r: httpx.Response(403, json={"error": {"code": 4, "message": "Application request limit reached"}})
    with pytest.raises(RuntimeError, match="rate limit"):
        _fb(app_limit).publish("x", "https://img")


def test_gateway_pages_and_a_revoked_instagram_login_read_plainly():
    with pytest.raises(RuntimeError, match="HTTP 502"):
        _publisher(lambda r: httpx.Response(502, text="<html>Bad Gateway</html>")).publish("x", "https://img")
    revoked = lambda r: httpx.Response(400, json={"error": {"code": 190, "message": "Invalid OAuth access token"}})
    with pytest.raises(RuntimeError, match="connect Instagram and Facebook again"):
        _publisher(revoked).publish("x", "https://img")


def test_processing_is_checked_about_once_a_minute_for_five_minutes():
    """Meta asks for status checks about once a minute, for no more than 5 minutes; quick ones go first."""
    sleeps = []
    pub = InstagramPublisher(lambda: "tok", "17841", True, lambda p: None, sleep=sleeps.append,
                             client=httpx.Client(transport=httpx.MockTransport(Graph(polls=1000))))
    with pytest.raises(RuntimeError, match="still processing"):
        pub.publish("x", "https://img")
    assert sum(sleeps) <= 300 and len(sleeps) <= 10 and max(sleeps) == 60


def test_a_status_check_that_fails_is_just_checked_again():
    g, failed = Graph(polls=2), []

    def handler(req):
        if req.method == "GET" and not failed:
            failed.append(req)
            return httpx.Response(503, text="busy")
        return g(req)

    assert _publisher(handler).publish("x", "https://img") == "ig_media_1"


# --- Facebook publisher -----------------------------------------------------------------------------

class FB:
    def __init__(self):
        self.calls = []

    def __call__(self, req):
        form = parse_qs(req.content.decode()) if req.content else {}
        self.calls.append((str(req.url), form, dict(req.headers)))
        if req.url.path.endswith("/video_reels"):
            return httpx.Response(200, json={"video_id": "v9", "upload_url": "x"} if form["upload_phase"] == ["start"] else {"success": True})
        if req.url.host == "rupload.facebook.com":
            return httpx.Response(200, json={"success": True})
        if req.url.path.endswith("/photos"):
            return httpx.Response(200, json={"id": "ph1", "post_id": "555_1"})
        return httpx.Response(200, json={"id": "555_2"})


def _fb(handler, enabled=True):
    return FacebookPublisher(lambda: ("555", "pt"), enabled, lambda p: f"https://achados.example/m/{p.name}",
                             client=httpx.Client(transport=httpx.MockTransport(handler)))


def test_facebook_video_goes_out_as_a_reel(tmp_path):
    v = tmp_path / "v.mp4"
    v.write_bytes(b"\x00")
    g = FB()
    assert _fb(g).publish("Legenda", "https://img", files=[("video", v, "video/mp4")]) == "v9"
    start, upload, finish = g.calls
    assert start[0].endswith("/555/video_reels") and start[1]["access_token"] == ["pt"]
    assert upload[0] == "https://rupload.facebook.com/video-upload/v27.0/v9"
    assert upload[2]["file_url"] == "https://achados.example/m/v.mp4" and upload[2]["authorization"] == "OAuth pt"
    assert finish[1]["video_state"] == ["PUBLISHED"] and finish[1]["description"] == ["Legenda"]


def test_facebook_photo_and_text_posts():
    g = FB()
    assert _fb(g).publish("Legenda", "https://img") == "555_1"
    assert g.calls[0][0].endswith("/555/photos") and g.calls[0][1]["url"] == ["https://img"]
    g = FB()
    assert _fb(g).publish("Texto", None, link="https://l.example/x") == "555_2"
    assert g.calls[0][0].endswith("/555/feed") and g.calls[0][1]["link"] == ["https://l.example/x"]


def test_facebook_revoked_login_asks_to_reconnect_and_dry_run_calls_nothing():
    revoked = lambda r: httpx.Response(400, json={"error": {"code": 190, "message": "Error validating access token"}})
    with pytest.raises(RuntimeError, match="connect Instagram and Facebook again"):
        _fb(revoked).publish("x", "https://img")
    g = FB()
    assert _fb(g, enabled=False).publish("x", "https://img").startswith("dry-run-") and g.calls == []


# --- Wiring -----------------------------------------------------------------------------------------

def test_context_adds_each_channel_only_when_ready_and_switched_on(db):
    s = Settings(meta_app_id="app", meta_app_secret="sec", meta_config_id="cfg")
    assert not {"instagram", "facebook"} & set(make_context(s, db).publishers)
    _connect(db, instagram=False)
    pubs = make_context(s, db).publishers
    assert "instagram" not in pubs and pubs["facebook"].enabled is False  # sample data never goes public
    _connect(db)
    integrations.set_enabled(db, "facebook", False)
    pubs = make_context(s, db).publishers
    assert pubs["instagram"].user_id == "17841" and "facebook" not in pubs


def test_status_lists_both_channels_without_secrets(client, db):
    _connect(db, facebook=False)
    client.app.dependency_overrides[integrations_http] = meta_http
    body = client.get("/api/integrations").json()
    assert body["instagram"]["state"] == "ready" and body["instagram"]["name"] == "achados"
    assert body["facebook"]["state"] == "missing" and body["facebook"]["supported"] == ["video", "photo", "text"]
    assert "lt" not in str(body["instagram"].values()) and "pt" not in str(body["facebook"].values())
    assert client.get("/api/meta/callback?code=x&state=forged", follow_redirects=False).headers["location"].endswith("meta=failed#instagram")
    client.post("/api/meta/disconnect")
    assert client.get("/api/integrations").json()["facebook"]["state"] == "not_connected"


def test_names_an_older_version_saved_are_dropped_and_unreadable_names_show_as_unknown(db):
    put_secret(db, meta.SECRET, {"access_token": "lt", "expires_at": None,
                                 "instagram": {"user_id": "17841", "username": "old", "can_publish": True},
                                 "facebook": {"page_id": "555", "name": "Old", "page_token": "pt", "can_publish": True}})
    down = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500, json={"error": {"message": "x"}})))
    assert meta.names(db, "instagram", down) == {"name": None} and meta.names(db, "facebook", down) == {"name": None}
    saved = get_secret(db, meta.SECRET)
    assert "username" not in saved["instagram"] and "name" not in saved["facebook"]
