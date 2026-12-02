"""Instagram through our own Meta app ("Instagram API with Unified Login"): login and token.

New Meta apps use Unified Login: Facebook Login for Business with a login configuration made in the
App Dashboard. The configuration gives a business system-user token, which by default never
expires, and shares the chosen Instagram professional account with the app. A Meta app in
development mode (Standard Access) may publish to accounts with a role on the app, without App Review.

The token is kept in the settings table and never returned by the API.
"""

import secrets
import time
from urllib.parse import urlencode

import httpx
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import Setting

VERSION = "v27.0"
GRAPH = f"https://graph.facebook.com/{VERSION}"
DIALOG_URL = "https://www.facebook.com/dialog/oauth"  # as in the Login URL the App Dashboard generates
STATE_TTL = 15 * 60


class InstagramError(Exception):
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


def configured(settings: Settings) -> bool:
    return bool(settings.instagram_app_id and settings.instagram_app_secret and settings.instagram_config_id)


def redirect_uri(settings: Settings) -> str:
    return f"{settings.hub_url.rstrip('/')}/api/instagram/callback"


def start_login(session: Session, settings: Settings) -> str:
    if not configured(settings):
        raise InstagramError("INSTAGRAM_APP_ID, INSTAGRAM_APP_SECRET or INSTAGRAM_CONFIG_ID is not set")
    state = secrets.token_urlsafe(24)
    _put(session, "instagram_oauth", {"state": state, "at": time.time()})
    query = {"client_id": settings.instagram_app_id, "config_id": settings.instagram_config_id,
             "redirect_uri": redirect_uri(settings), "response_type": "code",
             "override_default_response_type": "true", "prompt": "login", "state": state}  # login: offers Instagram
    return f"{DIALOG_URL}?{urlencode(query)}"


def _json(resp: httpx.Response) -> dict:
    data = resp.json() if resp.content else {}
    if resp.status_code >= 400 or "error" in data:
        err = data.get("error") or {}
        raise InstagramError(f"instagram request failed: {err.get('message') if isinstance(err, dict) else err or resp.status_code}")
    return data


def finish_login(session: Session, settings: Settings, code: str, state: str, client: httpx.Client) -> None:
    saved = _get(session, "instagram_oauth")
    _put(session, "instagram_oauth", None)  # one use only
    if not saved or not secrets.compare_digest(saved.get("state", ""), state or ""):
        raise InstagramError("login state doesn't match; start the connection again from Ajustes")
    if time.time() - saved.get("at", 0) > STATE_TTL:
        raise InstagramError("login took too long; start the connection again from Ajustes")
    token = _json(client.get(f"{GRAPH}/oauth/access_token", params={
        "client_id": settings.instagram_app_id, "client_secret": settings.instagram_app_secret,
        "redirect_uri": redirect_uri(settings), "code": code,
    }))
    accounts = _json(client.get(f"{GRAPH}/me/assigned_instagram_accounts", params={
        "fields": "id,username", "access_token": token["access_token"]})).get("data") or []
    if not accounts:
        raise InstagramError("no Instagram account was shared in the login; connect again and pick the account")
    expires_in = int(token.get("expires_in") or 0)  # 0: the token never expires
    _put(session, "instagram_tokens", {
        "access_token": token["access_token"], "expires_at": time.time() + expires_in if expires_in else None,
        "user_id": str(accounts[0]["id"]), "username": accounts[0].get("username"),
    })


def access_token(session: Session) -> str:
    tokens = _get(session, "instagram_tokens")
    if not tokens:
        raise InstagramError("Instagram isn't connected; connect it in Ajustes")
    if tokens.get("expires_at") and time.time() >= tokens["expires_at"]:
        raise InstagramError("the Instagram connection expired; connect it again in Ajustes")
    return tokens["access_token"]


def connection(session: Session) -> dict:
    tokens = _get(session, "instagram_tokens")
    if not tokens:
        return {"connected": False, "username": None, "expires_at": None}
    expires_at = tokens.get("expires_at")
    return {"connected": not expires_at or time.time() < expires_at, "username": tokens.get("username"),
            "expires_at": expires_at}


def user_id(session: Session) -> str | None:
    return _get(session, "instagram_tokens").get("user_id")


def disconnect(session: Session) -> None:
    _put(session, "instagram_tokens", None)
