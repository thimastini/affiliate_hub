"""TikTok through our own TikTok app: the on/off switch, the posting mode, and the login (OAuth).

Modes (Ajustes → Integrações → TikTok):
- direct (default): posts to the owner's profile as "Only me". Unaudited apps can't post publicly, and
  TikTok won't audit personal tools, so the owner makes each post public in the TikTok app.
- inbox: sends the video or photos to the owner's TikTok inbox as a draft to finish and post in the app.

Tokens from TikTok's login last 2 hours and renew with a refresh token that lasts 180 days and is
replaced on every renewal. They're kept in the settings table and never returned by the API.
"""

import logging
import secrets
import time
from contextlib import nullcontext
from urllib.parse import urlencode

import httpx

from app.config import Settings
from app.store import Db
from app.store.users import get_secret, get_setting, put_oauth_state, put_secret, put_setting, take_oauth_state

AUTH_URL = "https://www.tiktok.com/v2/auth/authorize/"
TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"
REVOKE_URL = "https://open.tiktokapis.com/v2/oauth/revoke/"
log = logging.getLogger(__name__)
SCOPES = "user.info.basic,video.upload,video.publish"  # video.publish: direct (private) posts
MODES = ("off", "direct", "inbox")  # "off" is the switch turned off; the rest are modes
APP_MODES = ("direct", "inbox")
REFRESH_MARGIN = 10 * 60  # renew the access token this long before it expires


class TikTokError(Exception):
    pass


def settings(db: Db) -> dict:
    """{"enabled": bool, "mode": "direct" | "inbox"}; older saves used mode "off" for disabled."""
    saved = get_setting(db, "tiktok")
    stored = saved.get("mode", "off")
    chosen = stored if stored in APP_MODES else "direct"
    return {"enabled": bool(saved.get("enabled", stored in APP_MODES)), "mode": chosen}


def mode(db: Db) -> str:
    """The mode in effect: "off" while the switch is off."""
    s = settings(db)
    return s["mode"] if s["enabled"] else "off"


def set_mode(db: Db, value: str) -> None:
    if value not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    if value == "off":
        set_enabled(db, False)
        return
    put_setting(db, "tiktok", {**get_setting(db, "tiktok"), "mode": value, "enabled": True})


def set_enabled(db: Db, value: bool) -> None:
    current = settings(db)
    put_setting(db, "tiktok", {**get_setting(db, "tiktok"), "mode": current["mode"], "enabled": value})


def redirect_uri(settings: Settings) -> str:
    return f"{settings.hub_url.rstrip('/')}/api/tiktok/callback"


def start_login(db: Db, settings: Settings) -> str:
    """The TikTok login URL; the state value ties the callback to this person and guards it against forgery."""
    if not settings.tiktok_client_key:
        raise TikTokError("TIKTOK_CLIENT_KEY is not set")
    state = secrets.token_urlsafe(24)
    put_oauth_state(db.client, state, db.uid, "tiktok")
    query = {"client_key": settings.tiktok_client_key, "scope": SCOPES, "response_type": "code",
             "redirect_uri": redirect_uri(settings), "state": state}
    return f"{AUTH_URL}?{urlencode(query)}"


def _save_tokens(db: Db, data: dict) -> None:
    now = time.time()
    put_secret(db, "tiktok_tokens", {
        "access_token": data["access_token"],
        "refresh_token": data["refresh_token"],
        "expires_at": now + int(data.get("expires_in", 0)),
        "refresh_expires_at": now + int(data.get("refresh_expires_in", 0)),
        "open_id": data.get("open_id"),
        "scope": data.get("scope"),
    })


def _token_request(settings: Settings, client: httpx.Client, form: dict) -> dict:
    body = {"client_key": settings.tiktok_client_key, "client_secret": settings.tiktok_client_secret, **form}
    resp = client.post(TOKEN_URL, data=body, headers={"Content-Type": "application/x-www-form-urlencoded"})
    data = resp.json() if resp.content else {}
    if resp.status_code >= 400 or "access_token" not in data:
        raise TikTokError(f"tiktok token request failed: {data.get('error_description') or data.get('error') or resp.status_code}")
    return data


def finish_login(db: Db, settings: Settings, code: str, state: str, client: httpx.Client) -> None:
    if take_oauth_state(db.client, state, "tiktok") != db.uid:  # one use only, 15 minutes, same person
        raise TikTokError("login state doesn't match; start the connection again from Ajustes")
    data = _token_request(settings, client, {"code": code, "grant_type": "authorization_code",
                                             "redirect_uri": redirect_uri(settings)})
    _save_tokens(db, data)


def access_token(db: Db, settings: Settings, client: httpx.Client | None = None) -> str:
    """A valid access token, renewed first when it's about to expire."""
    tokens = get_secret(db, "tiktok_tokens")
    if not tokens:
        raise TikTokError("TikTok isn't connected; connect it in Ajustes")
    if time.time() < tokens["expires_at"] - REFRESH_MARGIN:
        return tokens["access_token"]
    if time.time() >= tokens.get("refresh_expires_at", 0):
        raise TikTokError("the TikTok connection expired; connect it again in Ajustes")
    with (nullcontext(client) if client else httpx.Client(timeout=30)) as c:
        data = _token_request(settings, c, {"grant_type": "refresh_token", "refresh_token": tokens["refresh_token"]})
    _save_tokens(db, data)  # TikTok returns a new refresh token every time
    return data["access_token"]


def connection(db: Db) -> dict:
    tokens = get_secret(db, "tiktok_tokens")
    if not tokens:
        return {"connected": False, "expires_at": None}
    return {"connected": time.time() < tokens.get("refresh_expires_at", 0),
            "expires_at": tokens.get("refresh_expires_at")}


def revoke(db: Db, settings: Settings, client: httpx.Client | None = None) -> None:
    """Ask TikTok to drop the hub's access, as its docs ask on disconnect. Never raises."""
    token = get_secret(db, "tiktok_tokens").get("access_token")
    if not token:
        return
    try:
        with (nullcontext(client) if client else httpx.Client(timeout=10)) as c:
            resp = c.post(REVOKE_URL, data={"client_key": settings.tiktok_client_key,
                                            "client_secret": settings.tiktok_client_secret, "token": token})
        if resp.status_code >= 400:
            log.warning("tiktok revoke refused for %s: %s", db.uid, resp.status_code)
    except httpx.HTTPError:
        log.warning("tiktok revoke failed for %s", db.uid, exc_info=True)


def disconnect(db: Db) -> None:
    put_secret(db, "tiktok_tokens", None)
