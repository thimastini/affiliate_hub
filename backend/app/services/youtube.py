"""YouTube Shorts through our own Google Cloud project: the login (OAuth) and its tokens.

Since Nov 2, 2026, videos uploaded from unverified API projects are no longer locked to private, so
the owner's own project may post publicly without Google's audit. Access tokens last an hour and
renew with a refresh token. That token stops working if access is revoked, or after 7 days while the
consent screen is in "Testing" (publish it to "In production"); then Ajustes asks to connect again.
Tokens stay in the settings table and are never returned by the API.
"""

import secrets
import time
from urllib.parse import urlencode

import httpx
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import Setting

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3"
# upload: post videos; readonly: show which channel is connected
SCOPES = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"
STATE_TTL = 15 * 60
REFRESH_MARGIN = 5 * 60


class YouTubeError(Exception):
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
    return bool(settings.youtube_client_id and settings.youtube_client_secret)


def redirect_uri(settings: Settings) -> str:
    return f"{settings.hub_url.rstrip('/')}/api/youtube/callback"


def start_login(session: Session, settings: Settings) -> str:
    if not configured(settings):
        raise YouTubeError("YOUTUBE_CLIENT_ID or YOUTUBE_CLIENT_SECRET is not set")
    state = secrets.token_urlsafe(24)
    _put(session, "youtube_oauth", {"state": state, "at": time.time()})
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


def finish_login(session: Session, settings: Settings, code: str, state: str, client: httpx.Client) -> None:
    saved = _get(session, "youtube_oauth")
    _put(session, "youtube_oauth", None)  # one use only
    if not saved or not secrets.compare_digest(saved.get("state", ""), state or ""):
        raise YouTubeError("login state doesn't match; start the connection again from Ajustes")
    if time.time() - saved.get("at", 0) > STATE_TTL:
        raise YouTubeError("login took too long; start the connection again from Ajustes")
    data = _token_request(settings, client, {"code": code, "grant_type": "authorization_code",
                                             "redirect_uri": redirect_uri(settings)})
    resp = client.get(f"{API}/channels", params={"part": "snippet", "mine": "true"},
                      headers={"Authorization": f"Bearer {data['access_token']}"})
    channels = (resp.json() if resp.status_code < 400 else {}).get("items") or []
    if not channels:
        raise YouTubeError("this Google account has no YouTube channel; create one, or pick the channel's account")
    _put(session, "youtube_tokens", {
        "access_token": data["access_token"], "refresh_token": data.get("refresh_token"),
        "expires_at": time.time() + int(data.get("expires_in", 0)),
        "channel_id": channels[0]["id"], "channel_title": channels[0]["snippet"].get("title"),
    })


def access_token(session: Session, settings: Settings, client: httpx.Client | None = None) -> str:
    """A valid access token, renewed first when it's about to expire."""
    tokens = _get(session, "youtube_tokens")
    if not tokens or not tokens.get("refresh_token"):
        raise YouTubeError("YouTube isn't connected; connect it in Ajustes")
    if time.time() < tokens["expires_at"] - REFRESH_MARGIN:
        return tokens["access_token"]
    with (client or httpx.Client(timeout=30)) as c:
        try:
            data = _token_request(settings, c, {"grant_type": "refresh_token", "refresh_token": tokens["refresh_token"]})
        except YouTubeError as exc:
            if "expired or revoked" in str(exc) or "invalid_grant" in str(exc):
                disconnect(session)  # Ajustes then shows it as disconnected
                raise YouTubeError("the YouTube connection expired; connect it again in Ajustes") from exc
            raise
    # Google usually leaves the refresh token out of a renewal: keep the one we have.
    _put(session, "youtube_tokens", {**tokens, "access_token": data["access_token"],
                                     "refresh_token": data.get("refresh_token") or tokens["refresh_token"],
                                     "expires_at": time.time() + int(data.get("expires_in", 0))})
    return data["access_token"]


def connection(session: Session) -> dict:
    tokens = _get(session, "youtube_tokens")
    return {"connected": bool(tokens.get("refresh_token")), "channel": tokens.get("channel_title")}


def disconnect(session: Session) -> None:
    _put(session, "youtube_tokens", None)
