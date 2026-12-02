"""Instagram through our own Meta app ("Instagram API with Instagram Login"): login and tokens.

A Meta app in development mode (Standard Access) may publish to Instagram accounts that have a role
on the app, without App Review. The account must be professional (Business or Creator).

Login gives a 1-hour token that is swapped right away for a 60-day one. A 60-day token can be renewed
once it is a day old, for another 60 days; the hub renews it when it's used and older than a day.
shortcut: renewal only happens on use (publishing or opening Ajustes); a daily job would cover
60 idle days, upgrade if posting ever pauses that long.
Tokens are kept in the settings table and never returned by the API.
"""

import secrets
import time
from urllib.parse import urlencode

import httpx
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import Setting

AUTH_URL = "https://www.instagram.com/oauth/authorize"
CODE_URL = "https://api.instagram.com/oauth/access_token"
GRAPH = "https://graph.instagram.com"
VERSION = "v27.0"
SCOPES = "instagram_business_basic,instagram_business_content_publish"
STATE_TTL = 15 * 60
RENEW_AFTER = 24 * 3600  # Meta only renews tokens at least a day old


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


def redirect_uri(settings: Settings) -> str:
    return f"{settings.hub_url.rstrip('/')}/api/instagram/callback"


def start_login(session: Session, settings: Settings) -> str:
    if not settings.instagram_app_id:
        raise InstagramError("INSTAGRAM_APP_ID is not set")
    state = secrets.token_urlsafe(24)
    _put(session, "instagram_oauth", {"state": state, "at": time.time()})
    query = {"client_id": settings.instagram_app_id, "redirect_uri": redirect_uri(settings),
             "response_type": "code", "scope": SCOPES, "state": state}
    return f"{AUTH_URL}?{urlencode(query)}"


def _json(resp: httpx.Response) -> dict:
    data = resp.json() if resp.content else {}
    if resp.status_code >= 400 or "error" in data or "error_type" in data:
        err = data.get("error")
        msg = err.get("message") if isinstance(err, dict) else data.get("error_message") or err
        raise InstagramError(f"instagram request failed: {msg or resp.status_code}")
    return data


def _save(session: Session, token: str, expires_in: int, account: dict) -> None:
    now = time.time()
    _put(session, "instagram_tokens", {"access_token": token, "issued_at": now, "expires_at": now + int(expires_in),
                                       "user_id": str(account["user_id"]), "username": account.get("username")})


def finish_login(session: Session, settings: Settings, code: str, state: str, client: httpx.Client) -> None:
    saved = _get(session, "instagram_oauth")
    _put(session, "instagram_oauth", None)  # one use only
    if not saved or not secrets.compare_digest(saved.get("state", ""), state or ""):
        raise InstagramError("login state doesn't match; start the connection again from Ajustes")
    if time.time() - saved.get("at", 0) > STATE_TTL:
        raise InstagramError("login took too long; start the connection again from Ajustes")
    short = _json(client.post(CODE_URL, data={
        "client_id": settings.instagram_app_id, "client_secret": settings.instagram_app_secret,
        "grant_type": "authorization_code", "redirect_uri": redirect_uri(settings),
        "code": code.removesuffix("#_"),
    }))
    short = short["data"][0] if isinstance(short.get("data"), list) else short
    long = _json(client.get(f"{GRAPH}/access_token", params={
        "grant_type": "ig_exchange_token", "client_secret": settings.instagram_app_secret,
        "access_token": short["access_token"],
    }))
    account = _json(client.get(f"{GRAPH}/{VERSION}/me", params={
        "fields": "user_id,username", "access_token": long["access_token"]}))
    _save(session, long["access_token"], long.get("expires_in", 0), account)


def access_token(session: Session, client: httpx.Client | None = None) -> str:
    """A valid long-lived token, renewed first when it's older than a day."""
    tokens = _get(session, "instagram_tokens")
    if not tokens:
        raise InstagramError("Instagram isn't connected; connect it in Ajustes")
    now = time.time()
    if now >= tokens["expires_at"]:
        raise InstagramError("the Instagram connection expired; connect it again in Ajustes")
    if now - tokens.get("issued_at", now) < RENEW_AFTER:
        return tokens["access_token"]
    try:
        with (client or httpx.Client(timeout=30)) as c:
            data = _json(c.get(f"{GRAPH}/refresh_access_token", params={
                "grant_type": "ig_refresh_token", "access_token": tokens["access_token"]}))
    except (InstagramError, httpx.HTTPError):
        return tokens["access_token"]  # still valid; renewal is retried next time
    _save(session, data["access_token"], data.get("expires_in", 0), tokens)
    return data["access_token"]


def connection(session: Session) -> dict:
    tokens = _get(session, "instagram_tokens")
    if not tokens:
        return {"connected": False, "username": None, "expires_at": None}
    return {"connected": time.time() < tokens.get("expires_at", 0), "username": tokens.get("username"),
            "expires_at": tokens.get("expires_at")}


def user_id(session: Session) -> str | None:
    return _get(session, "instagram_tokens").get("user_id")


def disconnect(session: Session) -> None:
    _put(session, "instagram_tokens", None)
