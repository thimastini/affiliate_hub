"""YouTube Shorts through our own Google Cloud project: the login (OAuth) and its tokens.

Since Nov 2, 2026, videos uploaded from unverified API projects are no longer locked to private, so
the owner's own project may post publicly without Google's audit. Access tokens last an hour and
renew with a refresh token. That token stops working if access is revoked, or after 7 days while the
consent screen is in "Testing" (publish it to "In production"); then Ajustes asks to connect again.
Tokens stay in the settings table and are never returned by the API.
"""

import secrets
import time
import logging
from contextlib import nullcontext
from urllib.parse import urlencode

import httpx

from app.config import Settings
from app.store import Db
from app.store.users import get_secret, put_oauth_state, put_secret, take_oauth_state

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3"
# upload: post videos; readonly: show which channel is connected
SCOPES = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"
REFRESH_MARGIN = 5 * 60
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
# YouTube's policies allow keeping data from the person's account for 30 days at most, so the channel name
# is read live (cached a few minutes in memory) instead of stored.
NAME_TTL = 600
NAME_TIMEOUT = 5  # seconds; a name that slow shows as unknown rather than holding up Ajustes
_names: dict[str, tuple[float, dict]] = {}
log = logging.getLogger(__name__)


class YouTubeError(Exception):
    pass


def configured(settings: Settings) -> bool:
    return bool(settings.youtube_client_id and settings.youtube_client_secret)


def redirect_uri(settings: Settings) -> str:
    return f"{settings.hub_url.rstrip('/')}/api/youtube/callback"


def start_login(db: Db, settings: Settings) -> str:
    if not configured(settings):
        raise YouTubeError("YOUTUBE_CLIENT_ID or YOUTUBE_CLIENT_SECRET is not set")
    state = secrets.token_urlsafe(24)
    put_oauth_state(db.client, state, db.uid, "youtube")
    query = {"client_id": settings.youtube_client_id, "redirect_uri": redirect_uri(settings), "response_type": "code",
             "scope": SCOPES, "access_type": "offline", "prompt": "consent", "state": state}  # consent: always a refresh token
    return f"{AUTH_URL}?{urlencode(query)}"


def _token_request(settings: Settings, client: httpx.Client, form: dict) -> dict:
    body = {"client_id": settings.youtube_client_id, "client_secret": settings.youtube_client_secret, **form}
    resp = client.post(TOKEN_URL, data=body)
    data = resp.json() if resp.content else {}
    if resp.status_code >= 400 or "access_token" not in data:
        raise YouTubeError(f"google token request failed: {data.get('error_description') or data.get('error') or resp.status_code}")
    return data


def finish_login(db: Db, settings: Settings, code: str, state: str, client: httpx.Client) -> None:
    if take_oauth_state(db.client, state, "youtube") != db.uid:  # one use only, 15 minutes, same person
        raise YouTubeError("login state doesn't match; start the connection again from Ajustes")
    data = _token_request(settings, client, {"code": code, "grant_type": "authorization_code",
                                             "redirect_uri": redirect_uri(settings)})
    resp = client.get(f"{API}/channels", params={"part": "snippet", "mine": "true"},
                      headers={"Authorization": f"Bearer {data['access_token']}"})
    channels = (resp.json() if resp.status_code < 400 else {}).get("items") or []
    if not channels:
        raise YouTubeError("this Google account has no YouTube channel; create one, or pick the channel's account")
    put_secret(db, "youtube_tokens", {
        "access_token": data["access_token"], "refresh_token": data.get("refresh_token"),
        "expires_at": time.time() + int(data.get("expires_in", 0)),
    })


def access_token(db: Db, settings: Settings, client: httpx.Client | None = None) -> str:
    """A valid access token, renewed first when it's about to expire."""
    tokens = get_secret(db, "youtube_tokens")
    if not tokens or not tokens.get("refresh_token"):
        raise YouTubeError("YouTube isn't connected; connect it in Ajustes")
    if time.time() < tokens["expires_at"] - REFRESH_MARGIN:
        return tokens["access_token"]
    with (nullcontext(client) if client else httpx.Client(timeout=30)) as c:  # the caller's client stays open
        try:
            data = _token_request(settings, c, {"grant_type": "refresh_token", "refresh_token": tokens["refresh_token"]})
        except YouTubeError as exc:
            if "expired or revoked" in str(exc) or "invalid_grant" in str(exc):
                disconnect(db)  # Ajustes then shows it as disconnected
                raise YouTubeError("the YouTube connection expired; connect it again in Ajustes") from exc
            raise
    # Google usually leaves the refresh token out of a renewal: keep the one we have.
    tokens = {k: v for k, v in tokens.items() if k not in ("channel_id", "channel_title")}  # stored by older versions
    put_secret(db, "youtube_tokens", {**tokens, "access_token": data["access_token"],
                                     "refresh_token": data.get("refresh_token") or tokens["refresh_token"],
                                     "expires_at": time.time() + int(data.get("expires_in", 0))})
    return data["access_token"]


def connection(db: Db) -> dict:
    return {"connected": bool(get_secret(db, "youtube_tokens").get("refresh_token"))}


def names(db: Db, settings: Settings, client: httpx.Client | None = None) -> dict:
    """The connected channel's name, read from YouTube; None when it can't be read."""
    if not connection(db)["connected"]:
        return {"channel": None}
    hit = _names.get(db.uid)
    if hit and time.time() - hit[0] < NAME_TTL:
        return hit[1]
    try:
        token = access_token(db, settings, client)
        with (nullcontext(client) if client else httpx.Client(timeout=10)) as c:
            resp = c.get(f"{API}/channels", params={"part": "snippet", "mine": "true"},
                         headers={"Authorization": f"Bearer {token}"}, timeout=NAME_TIMEOUT)
        items = (resp.json() if resp.status_code < 400 else {}).get("items") or []
    except (YouTubeError, httpx.HTTPError, ValueError):
        items = []
    out = {"channel": items[0]["snippet"].get("title") if items else None}
    if out["channel"]:
        _names[db.uid] = (time.time(), out)
    return out


def revoke(db: Db, client: httpx.Client | None = None) -> None:
    """Ask Google to drop the hub's access (YouTube's policies require it on disconnect). Never raises."""
    tokens = get_secret(db, "youtube_tokens")
    token = tokens.get("refresh_token") or tokens.get("access_token")
    if not token:
        return
    try:
        with (nullcontext(client) if client else httpx.Client(timeout=10)) as c:
            resp = c.post(REVOKE_URL, data={"token": token})
        if resp.status_code >= 400:
            log.warning("google revoke refused for %s: %s", db.uid, resp.status_code)
    except httpx.HTTPError:
        log.warning("google revoke failed for %s", db.uid, exc_info=True)


def disconnect(db: Db) -> None:
    _names.pop(db.uid, None)
    put_secret(db, "youtube_tokens", None)
