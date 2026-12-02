"""Each person's Telegram channel, posted to by one shared hub bot (TELEGRAM_BOT_TOKEN in .env).

A person adds the hub's bot as an admin of their own channel and types its @name; posts in a channel show
the channel's name, not the bot's. The channel in .env (phase 1) stays the owner's until they connect one.
"""

import re
import time

import httpx

from app.config import NAME_TIMEOUT, Settings
from app.connectors.registry import shares_keys
from app.store import Db
from app.store.users import get_setting, put_setting

KEY = "telegram_channel"
TEST_TEXT = "✅ Teste do Achadinhos Hub: os posts aprovados vão aparecer neste canal."
_bots: dict[str, str] = {}  # bot token -> @username, asked once per process
NAME_TTL = 600
_names: dict[str, tuple[float, dict]] = {}  # chat id -> title and @name, read from Telegram


class TelegramError(Exception):
    pass


def normalize(typed: str) -> str:
    """@name, name, t.me/name or a numeric -100… id, as Telegram's API wants it."""
    value = typed.strip()
    link = re.fullmatch(r"(?:https?://)?(?:t\.me|telegram\.me)/([A-Za-z][A-Za-z0-9_]{4,31})/?", value)
    if link:
        return f"@{link.group(1)}"
    if re.fullmatch(r"@?[A-Za-z][A-Za-z0-9_]{4,31}", value):
        return f"@{value.lstrip('@')}"
    if re.fullmatch(r"-100\d{5,}", value):
        return value
    raise TelegramError("Use o @nome do canal (por exemplo @achados_da_ana) ou o link t.me/…")


def _call(settings: Settings, client: httpx.Client, method: str, http_timeout: float | None = None, **params) -> dict:
    if not settings.telegram_bot_token:
        raise TelegramError("O bot do hub não está configurado no servidor (TELEGRAM_BOT_TOKEN).")
    resp = client.post(f"https://api.telegram.org/bot{settings.telegram_bot_token}/{method}", json=params,
                       **({"timeout": http_timeout} if http_timeout else {}))  # None would mean "wait forever"
    body = resp.json()
    if not body.get("ok"):
        raise TelegramError(body.get("description") or f"Telegram {method} failed")
    return body["result"]


def bot_username(settings: Settings, client: httpx.Client) -> str | None:
    token = settings.telegram_bot_token
    if not token:
        return None
    if token not in _bots:
        try:
            _bots[token] = _call(settings, client, "getMe", NAME_TIMEOUT)["username"]
        except (TelegramError, httpx.HTTPError):
            return None  # shown as "the hub's bot" until Telegram answers
    return _bots[token]


def connect(db: Db, settings: Settings, typed: str, client: httpx.Client) -> None:
    chat_id = normalize(typed)
    try:
        chat = _call(settings, client, "getChat", chat_id=chat_id)
    except TelegramError as exc:
        raise TelegramError("Não achei esse canal. Confira o @nome e se o bot do hub já é administrador dele.") from exc
    me = _call(settings, client, "getMe")
    _bots[settings.telegram_bot_token] = me["username"]
    member = _call(settings, client, "getChatMember", chat_id=chat["id"], user_id=me["id"])
    can_post = member.get("status") == "creator" or (
        member.get("status") == "administrator" and (chat.get("type") != "channel" or member.get("can_post_messages")))
    if not can_post:
        raise TelegramError(f"Adicione o bot @{me['username']} como administrador do canal, com permissão de publicar.")
    put_setting(db, KEY, {"chat_id": str(chat["id"])})
    _names[str(chat["id"])] = (time.time(), {"title": chat.get("title") or chat_id, "username": chat.get("username")})


def channel(db: "Db | None", settings: Settings) -> dict:
    own = get_setting(db, KEY) if db is not None else {}
    if own.get("chat_id"):
        if set(own) != {"chat_id"}:  # an older version also saved the title and @name: drop them
            put_setting(db, KEY, {"chat_id": own["chat_id"]})
        return {"chat_id": own["chat_id"], "source": "own"}
    if settings.telegram_channel_id and shares_keys(db):
        return {"chat_id": settings.telegram_channel_id, "source": "server"}
    return {}


def names(channel: dict, settings: Settings, client: httpx.Client) -> dict:
    """The channel's title and @name, read from Telegram and kept in memory for a while, never stored."""
    chat_id = channel["chat_id"]
    hit = _names.get(chat_id)
    if hit and time.time() - hit[0] < NAME_TTL:
        return hit[1]
    try:
        chat = _call(settings, client, "getChat", NAME_TIMEOUT, chat_id=chat_id)
    except (TelegramError, httpx.HTTPError, ValueError):
        return {"title": chat_id, "username": None}
    out = {"title": chat.get("title") or chat_id, "username": chat.get("username")}
    _names[chat_id] = (time.time(), out)
    return out


def send_test(db: Db, settings: Settings, client: httpx.Client) -> None:
    ch = channel(db, settings)
    if not ch:
        raise TelegramError("Conecte um canal primeiro.")
    _call(settings, client, "sendMessage", chat_id=ch["chat_id"], text=TEST_TEXT)


def disconnect(db: Db) -> None:
    put_setting(db, KEY, None)
