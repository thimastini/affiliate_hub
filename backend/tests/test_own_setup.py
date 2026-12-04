"""Each person sets up their own Shopee keys and Telegram channel, and picks what each channel posts."""

import json
from pathlib import Path

import httpx
import pytest

from app.config import Settings
from app.connectors.fixture import FixtureConnector
from app.connectors.registry import get_connector
from app.connectors.shopee import ShopeeConnector
from app.scheduler import make_context
from app.services import formats, integrations, shopee, telegram
from app.store import Db
from app.store.users import ensure_user, get_secret

SERVER_KEYS = dict(shopee_app_id="srv-id", shopee_app_secret="srv-secret", telegram_bot_token="BOT")


@pytest.fixture
def other(fs):
    """A second person: not the first allowed email, so the server's keys are never theirs."""
    ensure_user(fs, "u2", "u2@example.com", "Other")
    return Db(fs, "u2")


def shopee_http(ok=True):
    def handler(request):
        if not ok:
            return httpx.Response(200, json={"errors": [{"message": "Invalid Signature", "extensions": {"code": 10020}}]})
        return httpx.Response(200, json={"data": {"productOfferV2": {"nodes": [], "pageInfo": {"hasNextPage": False}}}})
    return httpx.Client(transport=httpx.MockTransport(handler))


# --- Shopee ---------------------------------------------------------------------

def test_server_keys_stay_the_owners(person, other):
    s = Settings(**SERVER_KEYS)
    assert isinstance(get_connector(s, person), ShopeeConnector)
    assert isinstance(get_connector(s, other), FixtureConnector)


def test_a_person_with_their_own_keys_searches_with_them(person, other):
    shopee.save_keys(other, " my-id ", "my-secret", client=shopee_http())
    conn = get_connector(Settings(**SERVER_KEYS), other)
    assert isinstance(conn, ShopeeConnector) and (conn.app_id, conn.secret) == ("my-id", "my-secret")
    shopee.save_keys(person, "own-id", "own-secret", client=shopee_http())  # the owner's own keys win over .env
    assert get_connector(Settings(**SERVER_KEYS), person).app_id == "own-id"


def test_keys_are_tested_before_they_are_saved(other):
    with pytest.raises(shopee.ShopeeKeysError, match="Invalid Signature"):
        shopee.save_keys(other, "bad", "bad", client=shopee_http(ok=False))
    assert get_secret(other, shopee.SECRET) == {}


def test_status_shows_a_hint_never_the_secret(other):
    shopee.save_keys(other, "123456789", "super-secret-value", client=shopee_http())
    st = shopee.status(other, Settings())
    assert st == {"source": "own", "app_id": "123456789"} and "super-secret" not in json.dumps(st)
    shopee.remove_keys(other)
    assert shopee.status(other, Settings()) == {"source": None, "app_id": None}


# --- Telegram -------------------------------------------------------------------

def test_channel_names_are_normalized():
    for typed in ("@achados_da_ana", "achados_da_ana", "t.me/achados_da_ana", "https://t.me/achados_da_ana/"):
        assert telegram.normalize(typed) == "@achados_da_ana"
    assert telegram.normalize("-1001234567890") == "-1001234567890"
    with pytest.raises(telegram.TelegramError):
        telegram.normalize("not a channel!")


def test_private_chats_are_found_by_the_address_telegram_web_shows():
    assert telegram.normalize("https://web.telegram.org/a/#-1001234567890") == "-1001234567890"
    assert telegram.normalize("web.telegram.org/k/#-1234567890") == "-1234567890"
    assert telegram.normalize("-123456789") == "-123456789"  # a small private group
    for invite in ("https://t.me/+UhyFTi01yrl4ZDgx", "t.me/joinchat/AAAAAE"):
        with pytest.raises(telegram.TelegramError, match="web.telegram.org"):  # bots can't open invite links
            telegram.normalize(invite)


def test_a_private_channel_id_without_its_100_prefix_still_connects(other):
    """Telegram Web's older version shows a channel as -1234567890; the API knows it as -1001234567890."""
    tried = []

    def handler(request):
        method = request.url.path.rsplit("/", 1)[-1]
        body = json.loads(request.content or b"{}")
        if method == "getChat":
            tried.append(body["chat_id"])
            if body["chat_id"] != "-1001234567890":
                return httpx.Response(400, json={"ok": False, "description": "Bad Request: chat not found"})
            return httpx.Response(200, json={"ok": True, "result": {"id": -1001234567890, "title": "Testes", "type": "channel"}})
        result = {"getMe": {"id": 99, "username": "achadinhos_hub_bot"},
                  "getChatMember": {"status": "administrator", "can_post_messages": True}}[method]
        return httpx.Response(200, json={"ok": True, "result": result})

    telegram.connect(other, Settings(**SERVER_KEYS), "web.telegram.org/k/#-1234567890",
                     httpx.Client(transport=httpx.MockTransport(handler)))
    assert tried == ["-1234567890", "-1001234567890"]
    assert telegram.channel(other, Settings(**SERVER_KEYS))["chat_id"] == "-1001234567890"


def tg_http(status="administrator", can_post=True, calls=None):
    def handler(request):
        method = request.url.path.rsplit("/", 1)[-1]
        body = json.loads(request.content or b"{}")
        if calls is not None:
            calls.append((method, body))
        result = {
            "getMe": {"id": 99, "username": "achadinhos_hub_bot"},
            "getChat": {"id": -1001, "title": "Achados da Ana", "username": "achados_da_ana", "type": "channel"},
            "getChatMember": {"status": status, "can_post_messages": can_post},
            "sendMessage": {"message_id": 7},
        }[method]
        return httpx.Response(200, json={"ok": True, "result": result})
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_connecting_a_channel_needs_the_bot_as_a_posting_admin(other):
    s = Settings(**SERVER_KEYS)
    with pytest.raises(telegram.TelegramError, match="@achadinhos_hub_bot"):
        telegram.connect(other, s, "@achados_da_ana", tg_http(status="member"))
    telegram.connect(other, s, "t.me/achados_da_ana", tg_http())
    assert telegram.channel(other, s) == {"chat_id": "-1001"}  # names are read live, not stored
    telegram._names.clear()
    assert telegram.names(telegram.channel(other, s), s, tg_http()) == {"title": "Achados da Ana", "username": "achados_da_ana"}


def test_telegram_answers_that_arent_json_dont_break_the_page():
    gateway = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(502, text="<html>Bad Gateway</html>")))
    assert telegram.bot_username(Settings(telegram_bot_token="ANOTHER"), gateway) is None


def test_each_person_posts_to_their_own_channel_through_the_shared_bot(person, other):
    s = Settings(**SERVER_KEYS)
    assert "telegram" not in make_context(s, other).publishers  # no channel yet: nothing to post to
    telegram.connect(other, s, "@achados_da_ana", tg_http())
    integrations.set_enabled(other, "telegram", True)  # new accounts start with it off
    pub = make_context(s, other).publishers["telegram"]
    assert (pub.token, pub.chat_id) == ("BOT", "-1001")
    assert "telegram" not in make_context(s, person).publishers  # the server has no channel of its own: the owner connects one too


def test_test_message_goes_to_the_persons_channel(other):
    s, calls = Settings(**SERVER_KEYS), []
    telegram.connect(other, s, "@achados_da_ana", tg_http())
    telegram.send_test(other, s, tg_http(calls=calls))
    assert calls[-1][0] == "sendMessage" and calls[-1][1]["chat_id"] == "-1001"


# --- What each channel posts ----------------------------------------------------

V, P1, P2 = ("video", Path("v.mp4"), "video/mp4"), ("image", Path("a.jpg"), "image/jpeg"), ("image", Path("b.jpg"), "image/jpeg")


def test_the_best_allowed_format_is_used():
    every = formats.SUPPORTED["telegram"]
    assert formats.pick([V, P1, P2], "https://img", every) == ("video", [V], None)
    assert formats.pick([V, P1, P2], "https://img", ["carousel", "photo"]) == ("carousel", [P1, P2], None)
    assert formats.pick([P1], "https://img", ["carousel", "photo"]) == ("photo", [P1], "https://img")
    assert formats.pick([], "https://img", ["photo"]) == ("photo", [], "https://img")
    assert formats.pick([V], None, ["text"]) == ("text", [], None)


def test_a_draft_without_an_allowed_format_skips_the_channel():
    assert formats.pick([P1], "https://img", ["video"]) is None
    assert formats.pick([], None, ["photo", "carousel"]) is None


def test_formats_are_saved_per_channel_and_checked(person):
    assert formats.allowed(person, "instagram") == formats.SUPPORTED["instagram"]  # everything by default
    formats.set_allowed(person, "instagram", ["photo", "video"])
    assert formats.allowed(person, "instagram") == ["video", "photo"]  # kept in preference order
    for bad in ([], ["text"], ["nope"]):
        with pytest.raises(ValueError):
            formats.set_allowed(person, "instagram", bad)


# --- API ------------------------------------------------------------------------

def test_api_saves_keys_and_channel_and_formats(client, db):
    from app.api import integrations as api

    client.app.dependency_overrides[api.get_http] = lambda: shopee_http()
    r = client.put("/api/integrations/shopee/keys", json={"app_id": "123", "secret": "s3cret"})
    assert r.status_code == 200 and r.json()["shopee"]["keys"] == {"source": "own", "app_id": "123"}
    assert "s3cret" not in r.text
    client.app.dependency_overrides[api.get_http] = lambda: shopee_http(ok=False)
    assert client.put("/api/integrations/shopee/keys", json={"app_id": "1", "secret": "x"}).status_code == 422

    client.app.dependency_overrides[api.get_settings] = lambda: Settings(**SERVER_KEYS)
    client.app.dependency_overrides[api.get_http] = lambda: tg_http()
    r = client.put("/api/integrations/telegram/channel", json={"channel": "@achados_da_ana"})
    assert r.status_code == 200, r.text
    assert r.json()["telegram"]["channel"]["title"] == "Achados da Ana"
    assert r.json()["telegram"]["bot"] == "achadinhos_hub_bot" and "BOT" not in r.text
    assert client.post("/api/integrations/telegram/test").status_code == 200

    r = client.put("/api/integrations/telegram/formats", json={"formats": ["text"]})
    assert r.status_code == 200 and r.json()["telegram"]["formats"] == ["text"]
    assert client.put("/api/integrations/youtube/formats", json={"formats": ["photo"]}).status_code == 422
