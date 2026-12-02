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

from app.config import Settings
from app.store import Db
from app.store.users import get_secret, put_oauth_state, put_secret, take_oauth_state

VERSION = "v27.0"
GRAPH = f"https://graph.facebook.com/{VERSION}"
DIALOG_URL = "https://www.facebook.com/dialog/oauth"  # as in the Login URL the App Dashboard generates


class InstagramError(Exception):
    pass


def configured(settings: Settings) -> bool:
    return bool(settings.instagram_app_id and settings.instagram_app_secret and settings.instagram_config_id)


def redirect_uri(settings: Settings) -> str:
    return f"{settings.hub_url.rstrip('/')}/api/instagram/callback"


def start_login(db: Db, settings: Settings) -> str:
    if not configured(settings):
        raise InstagramError("INSTAGRAM_APP_ID, INSTAGRAM_APP_SECRET or INSTAGRAM_CONFIG_ID is not set")
    state = secrets.token_urlsafe(24)
    put_oauth_state(db.client, state, db.uid, "instagram")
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


def finish_login(db: Db, settings: Settings, code: str, state: str, client: httpx.Client) -> None:
    if take_oauth_state(db.client, state, "instagram") != db.uid:  # one use only, 15 minutes, same person
        raise InstagramError("login state doesn't match; start the connection again from Ajustes")
    token = _json(client.get(f"{GRAPH}/oauth/access_token", params={
        "client_id": settings.instagram_app_id, "client_secret": settings.instagram_app_secret,
        "redirect_uri": redirect_uri(settings), "code": code,
    }))
    accounts = _json(client.get(f"{GRAPH}/me/assigned_instagram_accounts", params={
        "fields": "id,username", "access_token": token["access_token"]})).get("data") or []
    if not accounts:
        raise InstagramError("no Instagram account was shared in the login; connect again and pick the account")
    expires_in = int(token.get("expires_in") or 0)  # 0: the token never expires
    put_secret(db, "instagram_tokens", {
        "access_token": token["access_token"], "expires_at": time.time() + expires_in if expires_in else None,
        "user_id": str(accounts[0]["id"]), "username": accounts[0].get("username"),
    })


def access_token(db: Db) -> str:
    tokens = get_secret(db, "instagram_tokens")
    if not tokens:
        raise InstagramError("Instagram isn't connected; connect it in Ajustes")
    if tokens.get("expires_at") and time.time() >= tokens["expires_at"]:
        raise InstagramError("the Instagram connection expired; connect it again in Ajustes")
    return tokens["access_token"]


def connection(db: Db) -> dict:
    tokens = get_secret(db, "instagram_tokens")
    if not tokens:
        return {"connected": False, "username": None, "expires_at": None}
    expires_at = tokens.get("expires_at")
    return {"connected": not expires_at or time.time() < expires_at, "username": tokens.get("username"),
            "expires_at": expires_at}


def user_id(db: Db) -> str | None:
    return get_secret(db, "instagram_tokens").get("user_id")


def disconnect(db: Db) -> None:
    put_secret(db, "instagram_tokens", None)
