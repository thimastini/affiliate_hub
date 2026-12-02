"""TikTok through our own TikTok app: the on/off switch, the posting mode, and the login (OAuth).

Modes (Ajustes → Integrações → TikTok):
- direct (default): posts to the owner's profile as "Only me". Unaudited apps can't post publicly, and
  TikTok won't audit personal tools, so the owner makes each post public in the TikTok app.
- inbox: sends the video or photos to the owner's TikTok inbox as a draft to finish and post in the app.

Tokens from TikTok's login last 2 hours and renew with a refresh token that lasts 180 days and is
replaced on every renewal. They're kept in the settings table and never returned by the API.
"""

import secrets
import time
from urllib.parse import urlencode

import httpx
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import Setting

AUTH_URL = "https://www.tiktok.com/v2/auth/authorize/"
TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"
SCOPES = "user.info.basic,video.upload,video.publish"  # video.publish: direct (private) posts
MODES = ("off", "direct", "inbox")  # "off" is the switch turned off; the rest are modes
APP_MODES = ("direct", "inbox")
STATE_TTL = 15 * 60  # seconds a login attempt stays valid
REFRESH_MARGIN = 10 * 60  # renew the access token this long before it expires


class TikTokError(Exception):
    pass


def _get(session: Session, key: str) -> dict:
    row = session.get(Setting, key)
    return dict(row.value) if row else {}


def _put(session: Session, key: str, value: dict | None) -> None:
    row = session.get(Setting, key)
    if value is None:
        if row:
            session.delete(row)
    elif row:
        row.value = value
    else:
        session.add(Setting(key=key, value=value))
    session.commit()


def settings(session: Session) -> dict:
    """{"enabled": bool, "mode": "direct" | "inbox"}; older saves used mode "off" for disabled."""
    saved = _get(session, "tiktok")
    stored = saved.get("mode", "off")
    chosen = stored if stored in APP_MODES else "direct"
    return {"enabled": bool(saved.get("enabled", stored in APP_MODES)), "mode": chosen}


def mode(session: Session) -> str:
    """The mode in effect: "off" while the switch is off."""
    s = settings(session)
    return s["mode"] if s["enabled"] else "off"


def set_mode(session: Session, value: str) -> None:
    if value not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    if value == "off":
        set_enabled(session, False)
        return
    _put(session, "tiktok", {**_get(session, "tiktok"), "mode": value, "enabled": True})


def set_enabled(session: Session, value: bool) -> None:
    current = settings(session)
    _put(session, "tiktok", {**_get(session, "tiktok"), "mode": current["mode"], "enabled": value})


def redirect_uri(settings: Settings) -> str:
    return f"{settings.hub_url.rstrip('/')}/api/tiktok/callback"


def start_login(session: Session, settings: Settings) -> str:
    """The TikTok login URL; the state value guards the callback against forged requests."""
    if not settings.tiktok_client_key:
        raise TikTokError("TIKTOK_CLIENT_KEY is not set")
    state = secrets.token_urlsafe(24)
    _put(session, "tiktok_oauth", {"state": state, "at": time.time()})
    query = {"client_key": settings.tiktok_client_key, "scope": SCOPES, "response_type": "code",
             "redirect_uri": redirect_uri(settings), "state": state}
    return f"{AUTH_URL}?{urlencode(query)}"


def _save_tokens(session: Session, data: dict) -> None:
    now = time.time()
    _put(session, "tiktok_tokens", {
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


def finish_login(session: Session, settings: Settings, code: str, state: str, client: httpx.Client) -> None:
    saved = _get(session, "tiktok_oauth")
    _put(session, "tiktok_oauth", None)  # one use only
    if not saved or not secrets.compare_digest(saved.get("state", ""), state or ""):
        raise TikTokError("login state doesn't match; start the connection again from Ajustes")
    if time.time() - saved.get("at", 0) > STATE_TTL:
        raise TikTokError("login took too long; start the connection again from Ajustes")
    data = _token_request(settings, client, {"code": code, "grant_type": "authorization_code",
                                             "redirect_uri": redirect_uri(settings)})
    _save_tokens(session, data)


def access_token(session: Session, settings: Settings, client: httpx.Client | None = None) -> str:
    """A valid access token, renewed first when it's about to expire."""
    tokens = _get(session, "tiktok_tokens")
    if not tokens:
        raise TikTokError("TikTok isn't connected; connect it in Ajustes")
    if time.time() < tokens["expires_at"] - REFRESH_MARGIN:
        return tokens["access_token"]
    if time.time() >= tokens.get("refresh_expires_at", 0):
        raise TikTokError("the TikTok connection expired; connect it again in Ajustes")
    with (client or httpx.Client(timeout=30)) as c:
        data = _token_request(settings, c, {"grant_type": "refresh_token", "refresh_token": tokens["refresh_token"]})
    _save_tokens(session, data)  # TikTok returns a new refresh token every time
    return data["access_token"]


def connection(session: Session) -> dict:
    tokens = _get(session, "tiktok_tokens")
    if not tokens:
        return {"connected": False, "expires_at": None}
    return {"connected": time.time() < tokens.get("refresh_expires_at", 0),
            "expires_at": tokens.get("refresh_expires_at")}


def disconnect(session: Session) -> None:
    _put(session, "tiktok_tokens", None)
