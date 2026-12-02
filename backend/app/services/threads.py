"""Threads through our own Meta app's Threads use case. It has its own login, app ID and secret.

The login gives a 1-hour token, traded at once for a 60-day one. Threads renews a token only when it is at
least a day old and not expired; the hub renews it when it is a week old, on publishing and in the daily
cleanup run, so an unused login keeps going. Tokens stay in private settings, never returned by the API.
"""

import logging
import secrets
import time
from contextlib import nullcontext
from urllib.parse import urlencode

import httpx

from app.config import Settings
from app.store import Db
from app.store.users import get_secret, put_oauth_state, put_secret, take_oauth_state

log = logging.getLogger(__name__)
AUTH_URL = "https://threads.com/oauth/authorize"
BASE = "https://graph.threads.com"
GRAPH = f"{BASE}/v1.0"
SCOPES = "threads_basic,threads_content_publish"
SECRET = "threads_tokens"
RENEW_AFTER = 7 * 86400
NAME_TTL = 600
NAME_TIMEOUT = 5  # seconds; a name that slow shows as unknown rather than holding up Ajustes
_names: dict[str, tuple[float, dict]] = {}


class ThreadsError(Exception):
    pass


def configured(settings: Settings) -> bool:
    return bool(settings.threads_app_id and settings.threads_app_secret)


def redirect_uri(settings: Settings) -> str:
    return f"{settings.hub_url.rstrip('/')}/api/threads/callback"


def start_login(db: Db, settings: Settings) -> str:
    if not configured(settings):
        raise ThreadsError("THREADS_APP_ID or THREADS_APP_SECRET is not set")
    state = secrets.token_urlsafe(24)
    put_oauth_state(db.client, state, db.uid, "threads")
    query = {"client_id": settings.threads_app_id, "redirect_uri": redirect_uri(settings),
             "scope": SCOPES, "response_type": "code", "state": state}
    return f"{AUTH_URL}?{urlencode(query)}"


def _json(resp: httpx.Response) -> dict:
    data = resp.json() if resp.content else {}
    if resp.status_code >= 400 or "error" in data:
        err = data.get("error") or {}
        raise ThreadsError(f"threads request failed: {err.get('message') if isinstance(err, dict) else err or resp.status_code}")
    return data


def _save(db: Db, token: str, expires_in: int, user_id: str) -> None:
    now = time.time()
    put_secret(db, SECRET, {"access_token": token, "user_id": user_id,
                            "issued_at": now, "expires_at": now + expires_in})


def finish_login(db: Db, settings: Settings, code: str, state: str, client: httpx.Client) -> None:
    if take_oauth_state(db.client, state, "threads") != db.uid:  # one use only, 15 minutes, same person
        raise ThreadsError("login state doesn't match; start the connection again from Ajustes")
    short = _json(client.post(f"{BASE}/oauth/access_token", data={
        "client_id": settings.threads_app_id, "client_secret": settings.threads_app_secret,
        "code": code.removesuffix("#_"), "grant_type": "authorization_code", "redirect_uri": redirect_uri(settings),
    }))["access_token"]
    long = _json(client.get(f"{BASE}/access_token", params={
        "grant_type": "th_exchange_token", "client_secret": settings.threads_app_secret, "access_token": short}))
    me = _json(client.get(f"{GRAPH}/me", params={"fields": "id", "access_token": long["access_token"]}))
    _save(db, long["access_token"], int(long["expires_in"]), str(me["id"]))


def status(db: Db) -> dict:
    """"ready", "not_connected" or "expired". Local only; never a token."""
    tokens = get_secret(db, SECRET)
    if not tokens:
        return {"state": "not_connected"}
    if time.time() >= tokens["expires_at"]:
        return {"state": "expired"}
    return {"state": "ready"}


def names(db: Db, client: httpx.Client | None = None) -> dict:
    """The @username, read from Threads and kept in memory for a while, never stored. None when unreadable."""
    if not ready(db):
        return {"name": None}
    tokens = get_secret(db, SECRET)
    if "username" in tokens:  # saved by an older version: drop it
        put_secret(db, SECRET, {k: v for k, v in tokens.items() if k != "username"})
    hit = _names.get(db.uid)
    if hit and time.time() - hit[0] < NAME_TTL:
        return hit[1]
    try:
        with (nullcontext(client) if client else httpx.Client(timeout=10)) as c:
            out = {"name": _json(c.get(f"{GRAPH}/me", params={
                "fields": "username", "access_token": tokens["access_token"]}, timeout=NAME_TIMEOUT)).get("username")}
    except (ThreadsError, httpx.HTTPError, ValueError):
        return {"name": None}
    if out["name"]:
        _names[db.uid] = (time.time(), out)
    return out


def ready(db: Db) -> bool:
    return status(db)["state"] == "ready"


def renew(db: Db, client: httpx.Client | None = None) -> None:
    """Swap a week-old, still valid token for a new 60-day one. A failure keeps the current token."""
    tokens = get_secret(db, SECRET)
    if not tokens or time.time() >= tokens["expires_at"] or time.time() - tokens["issued_at"] < RENEW_AFTER:
        return
    try:
        data = _json((client or httpx.Client(timeout=20)).get(f"{BASE}/refresh_access_token", params={
            "grant_type": "th_refresh_token", "access_token": tokens["access_token"]}))
    except (ThreadsError, httpx.HTTPError):
        log.warning("threads token renewal failed for %s", db.uid, exc_info=True)
        return
    _save(db, data["access_token"], int(data["expires_in"]), tokens["user_id"])


def account(db: Db, client: httpx.Client | None = None) -> tuple[str, str]:
    """(user ID, token) for publishing, renewing the token first when it's a week old."""
    if not ready(db):
        raise ThreadsError("the Threads login isn't connected or expired; connect it again in Ajustes")
    renew(db, client)
    tokens = get_secret(db, SECRET)
    return tokens["user_id"], tokens["access_token"]


def disconnect(db: Db) -> None:
    _names.pop(db.uid, None)
    put_secret(db, SECRET, None)
