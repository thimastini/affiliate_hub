"""Pinterest publisher (API v5 sandbox) and publishing a draft to every automatic channel."""

import base64
import json
import time
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from app.api.integrations import get_http as integrations_http
from app.connectors.fixture import FixtureConnector
from app.jobs.publishing import publish_due
from app.config import Settings
from app.publishers.pinterest import PRODUCTION, SANDBOX, PinterestPublisher
from app.scheduler import make_context
from app.services import integrations
from app.services import pinterest as pinterest_svc
from app.store.users import get_secret, put_secret
from app.services.drafts import approve_draft
from app.store import drafts as store
from app.store import posts as post_store
from tests.test_publishing import NOW, RecordingPublisher, drafts  # noqa: F401  (fixture)

JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 50


def pinterest(handler, **kw):
    return PinterestPublisher(lambda: "tok", "board1", True, client=httpx.Client(transport=httpx.MockTransport(handler)), **kw)


def test_pin_uses_the_cover_photo_and_sandbox(tmp_path):
    seen = {}

    def handler(req):
        seen["url"], seen["auth"], seen["body"] = str(req.url), req.headers["authorization"], json.loads(req.content)
        return httpx.Response(201, json={"id": "987"})

    cover = tmp_path / "c.jpg"
    cover.write_bytes(JPG)
    pin_id = pinterest(handler).publish("Descrição #publi", "https://img/x.jpg", files=[("image", cover, "image/jpeg")],
                                       title="Organizador de gaveta", link="https://s.shopee.com.br/x")
    # Sandbox pins are visible only to their owner, so they count as simulated (the hub's "dry-run-" ids).
    assert pin_id == "dry-run-sandbox-987" and seen["url"] == f"{SANDBOX}/pins" and seen["auth"] == "Bearer tok"
    b = seen["body"]
    assert b["board_id"] == "board1" and b["title"] == "Organizador de gaveta" and b["link"] == "https://s.shopee.com.br/x"
    assert b["media_source"] == {"source_type": "image_base64", "content_type": "image/jpeg", "data": base64.b64encode(JPG).decode()}


def test_pin_falls_back_to_the_store_image_and_respects_limits():
    seen = {}

    def handler(req):
        seen["body"] = json.loads(req.content)
        return httpx.Response(201, json={"id": "1"})

    assert pinterest(handler, sandbox=False).publish("d" * 900, "https://img/x.jpg", title="t" * 150, link="https://l") == "1"
    b = seen["body"]
    assert b["media_source"] == {"source_type": "image_url", "url": "https://img/x.jpg"}
    assert len(b["title"]) == 100 and len(b["description"]) == 800


def test_a_webp_cover_falls_back_to_the_store_image(tmp_path):
    seen = {}

    def handler(req):
        seen["body"] = json.loads(req.content)
        return httpx.Response(201, json={"id": "1"})

    cover = tmp_path / "c.webp"
    cover.write_bytes(b"RIFF0000WEBP")
    # Pinterest takes only image/jpeg and image/png as base64 (ContentType in its v5 OpenAPI spec).
    pinterest(handler).publish("d", "https://img/x.jpg", files=[("image", cover, "image/webp")], title="t", link="l")
    assert seen["body"]["media_source"] == {"source_type": "image_url", "url": "https://img/x.jpg"}


def test_pin_errors_are_clear():
    with pytest.raises(RuntimeError, match="needs a photo"):
        pinterest(lambda r: httpx.Response(201, json={"id": "1"})).publish("d", None, title="t", link="l")
    with pytest.raises(RuntimeError, match="connect it again"):
        pinterest(lambda r: httpx.Response(401, json={"code": 2})).publish("d", "https://i", title="t", link="l")


def test_pinterest_rate_limit_reads_plainly():
    with pytest.raises(RuntimeError, match="rate limit"):
        pinterest(lambda r: httpx.Response(429, json={"code": 8, "message": "Too many requests"})).publish(
            "d", "https://i", title="t", link="l")


def test_dry_run_without_publishing_enabled():
    pub = PinterestPublisher(lambda: 1 / 0, "board1", False, client=httpx.Client(transport=httpx.MockTransport(lambda r: 1 / 0)))
    assert pub.publish("d", "https://i", title="t", link="l").startswith("dry-run-")


class FakePin(RecordingPublisher):
    channel, channel_code = "pinterest", "pin"

    def publish(self, text, image_url, files=None, title="", link=""):
        if self.fail:
            raise RuntimeError("pinterest down")
        self.sent.append((title, link))
        return f"pin{len(self.sent)}"


def test_a_draft_goes_to_every_channel_with_its_own_tracked_link(person, drafts):  # noqa: F811
    approve_draft(person, drafts[0].id, when=NOW - timedelta(minutes=5))
    tg, pin = RecordingPublisher(), FakePin()
    assert publish_due(person, FixtureConnector(), {"telegram": tg, "pinterest": pin}, NOW) == 2  # posts sent
    posts = {p.channel: p for p in post_store.recent(person, None, 10)}
    assert posts["telegram"].sub_id.startswith("tg-") and posts["pinterest"].sub_id.startswith("pin-")
    assert pin.sent[0][1] == posts["pinterest"].link and pin.sent[0][0]  # title from the Pinterest copy
    assert store.get(person, drafts[0].id).status == "published"


def test_a_failed_channel_is_retried_alone(person, drafts):  # noqa: F811
    approve_draft(person, drafts[0].id, when=NOW - timedelta(minutes=5))
    tg = RecordingPublisher()
    with pytest.raises(RuntimeError, match="pinterest: pinterest down"):
        publish_due(person, FixtureConnector(), {"telegram": tg, "pinterest": FakePin(fail=True)}, NOW)
    assert store.get(person, drafts[0].id).status == "failed"
    assert [p.channel for p in post_store.recent(person, None, 10)] == ["page", "telegram"]
    approve_draft(person, drafts[0].id, when=NOW + timedelta(hours=2))
    later = NOW + timedelta(hours=2, minutes=1)
    assert publish_due(person, FixtureConnector(), {"telegram": tg, "pinterest": FakePin()}, later) == 1
    assert len(tg.sent) == 1  # Telegram didn't get a duplicate
    assert sorted(p.channel for p in post_store.recent(person, None, 10)) == ["page", "pinterest", "telegram"]  # one card


def test_pending_app_approval_is_explained():
    with pytest.raises(RuntimeError, match="isn't approved yet"):
        pinterest(lambda r: httpx.Response(401, json={"code": 3, "message": "consumer type is not supported"})).publish(
            "d", "https://i", title="t", link="l")


def test_a_business_only_refusal_is_explained():
    with pytest.raises(RuntimeError, match="business account"):
        pinterest(lambda r: httpx.Response(403, json={"code": 403, "message": "PINNER_DATA_ACCESS_DENIED"})).publish(
            "d", "https://i", title="t", link="l")


# --- Each person's own Pinterest login (OAuth) -------------------------------------------------

SETTINGS = Settings(pinterest_app_id="pid", pinterest_app_secret="psec", hub_url="https://hub.example")
BASIC = "Basic " + base64.b64encode(b"pid:psec").decode()


def _connect(db, expires_at=None, sandbox=True, board=True):
    put_secret(db, "pinterest_tokens", {
        "access_token": "pina_at", "refresh_token": "pinr_rt", "expires_at": expires_at or time.time() + 30 * 86400,
        "sandbox": sandbox, "username": "achados", **({"board_id": "b1", "board_name": "Cozinha"} if board else {})})


def _state(db):
    return parse_qs(urlparse(pinterest_svc.start_login(db, SETTINGS)).query)["state"][0]


def test_login_asks_only_for_the_scopes_it_uses_and_keeps_the_account(db):
    q = parse_qs(urlparse(pinterest_svc.start_login(db, SETTINGS)).query)
    assert q["client_id"] == ["pid"] and q["response_type"] == ["code"]
    assert q["redirect_uri"] == ["https://hub.example/api/pinterest/callback"]
    # Creating a pin needs boards:write too (security of pins/create in Pinterest's v5 OpenAPI spec).
    assert set(q["scope"][0].split(",")) == {"boards:read", "boards:write", "pins:read", "pins:write", "user_accounts:read"}
    seen = []

    def handler(req):
        seen.append(req)
        if req.url.path.endswith("/oauth/token"):
            return httpx.Response(200, json={"access_token": "pina_1", "refresh_token": "pinr_1", "expires_in": 2592000})
        return httpx.Response(200, json={"username": "achados"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with pytest.raises(pinterest_svc.PinterestError, match="doesn't match"):
        pinterest_svc.finish_login(db, SETTINGS, "c", "forged", client)
    pinterest_svc.finish_login(db, SETTINGS, "code1", _state(db), client)
    (token_req,) = seen  # no account read at login: names are read live, not stored
    assert str(token_req.url) == f"{SANDBOX}/oauth/token" and token_req.headers["authorization"] == BASIC
    form = parse_qs(token_req.content.decode())
    assert form == {"grant_type": ["authorization_code"], "code": ["code1"],
                    "redirect_uri": ["https://hub.example/api/pinterest/callback"]}
    assert pinterest_svc.connection(db, SETTINGS) == {"connected": True, "board_id": None}
    assert pinterest_svc.names(db, SETTINGS, client) == {"username": "achados", "board_name": None}
    assert pinterest_svc.access_token(db, SETTINGS) == "pina_1"


def test_production_logins_use_the_production_api(db):
    s = Settings(pinterest_app_id="pid", pinterest_app_secret="psec", pinterest_sandbox=False)
    urls = []

    def handler(req):
        urls.append(str(req.url))
        if req.url.path.endswith("/oauth/token"):
            return httpx.Response(200, json={"access_token": "a", "refresh_token": "r", "expires_in": 10})
        return httpx.Response(200, json={"username": "u"})

    pinterest_svc.finish_login(db, s, "c", _state(db), httpx.Client(transport=httpx.MockTransport(handler)))
    assert urls == [f"{PRODUCTION}/oauth/token"]


def test_renewal_saves_the_new_refresh_token(db):
    _connect(db, expires_at=time.time() - 1)
    seen = []

    def handler(req):
        seen.append(req)
        return httpx.Response(200, json={"access_token": "pina_new", "refresh_token": "pinr_new", "expires_in": 2592000})

    assert pinterest_svc.access_token(db, SETTINGS, httpx.Client(transport=httpx.MockTransport(handler))) == "pina_new"
    assert parse_qs(seen[0].content.decode()) == {"grant_type": ["refresh_token"], "refresh_token": ["pinr_rt"]}
    saved = get_secret(db, "pinterest_tokens")
    assert saved["refresh_token"] == "pinr_new" and saved["board_id"] == "b1"  # the board choice survives


def test_a_refused_renewal_disconnects(db):
    _connect(db, expires_at=time.time() - 1)
    client = httpx.Client(transport=httpx.MockTransport(
        lambda r: httpx.Response(400, json={"code": 1, "message": "Invalid refresh token"})))
    with pytest.raises(pinterest_svc.PinterestError, match="connect it again"):
        pinterest_svc.access_token(db, SETTINGS, client)
    assert not pinterest_svc.connection(db, SETTINGS)["connected"]


def test_a_login_from_the_other_environment_counts_as_disconnected(db):
    _connect(db, sandbox=False)  # tokens from production don't work in the sandbox, and the other way round
    assert pinterest_svc.connection(db, SETTINGS)["connected"] is False
    with pytest.raises(pinterest_svc.PinterestError, match="connect it again"):
        pinterest_svc.access_token(db, SETTINGS)


def test_boards_page_through_and_only_a_listed_board_can_be_chosen(db):
    _connect(db, board=False)
    pages = iter([{"items": [{"id": "b1", "name": "Cozinha"}], "bookmark": "n"},
                  {"items": [], "bookmark": "m"},  # the sandbox can send empty pages with a bookmark
                  {"items": [{"id": "b2", "name": "Casa"}], "bookmark": None}])
    seen = []

    def handler(req):
        seen.append(req)
        return httpx.Response(200, json=next(pages))

    client = httpx.Client(transport=httpx.MockTransport(handler))
    assert pinterest_svc.boards(db, SETTINGS, client) == [{"id": "b1", "name": "Cozinha"}, {"id": "b2", "name": "Casa"}]
    assert seen[0].url.params["page_size"] == "250" and seen[1].url.params["bookmark"] == "n"
    listed = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"items": [{"id": "b2", "name": "Casa"}]})))
    with pytest.raises(pinterest_svc.PinterestError, match="not one of your boards"):
        pinterest_svc.set_board(db, SETTINGS, "someone-elses", listed)
    pinterest_svc.set_board(db, SETTINGS, "b2", listed)
    assert pinterest_svc.connection(db, SETTINGS)["board_id"] == "b2"


def test_a_business_only_refusal_on_the_board_list_is_explained(db):
    _connect(db, board=False)  # new apps may get this for non-business accounts as soon as they read boards
    refused = httpx.Client(transport=httpx.MockTransport(
        lambda r: httpx.Response(403, json={"code": 403, "message": "PINNER_DATA_ACCESS_DENIED"})))
    with pytest.raises(pinterest_svc.PinterestError, match="conta comercial"):
        pinterest_svc.boards(db, SETTINGS, refused)


def test_context_adds_pinterest_per_person_once_a_board_is_chosen(db):
    s = Settings(pinterest_app_id="pid", pinterest_app_secret="psec")
    assert "pinterest" not in make_context(s, db).publishers
    _connect(db, board=False)
    assert "pinterest" not in make_context(s, db).publishers  # no board yet: skip, don't dry-run
    _connect(db)
    integrations.set_live(db, True)
    pub = make_context(s, db).publishers["pinterest"]
    assert pub.board_id == "b1" and pub.enabled  # sandbox pins are private, so sample data may go there
    integrations.set_enabled(db, "pinterest", False)
    assert "pinterest" not in make_context(s, db).publishers


def test_status_and_routes_never_show_tokens(client, db):
    _connect(db)
    client.app.dependency_overrides[integrations_http] = lambda: httpx.Client(transport=httpx.MockTransport(
        lambda r: httpx.Response(200, json={"username": "achados"} if r.url.path.endswith("/user_account") else {"name": "Cozinha"})))
    body = client.get("/api/integrations").json()["pinterest"]
    assert body["connected"] and body["username"] == "achados" and body["board_name"] == "Cozinha"
    assert "pina_at" not in str(body) and "pinr_rt" not in str(body)
    assert client.get("/api/pinterest/callback?code=x&state=forged", follow_redirects=False).headers["location"].endswith(
        "pinterest=failed#pinterest")
    assert client.post("/api/pinterest/disconnect").json()["connected"] is False
