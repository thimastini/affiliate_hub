"""Each person's own Pinterest login (OAuth) and the board their pins go to.

Sandbox (PINTEREST_SANDBOX, the default) until Pinterest approves the app: sandbox pins are visible only
to their owner. Sandbox and production tokens don't work in each other's API, so a login made in the
other environment counts as disconnected. Access tokens last 30 days; every renewal also returns a new
refresh token, which must replace the old one. Tokens stay in the person's private settings and are
never returned by the API.
"""

import secrets
import time
from contextlib import nullcontext
from urllib.parse import urlencode

import httpx

from app.config import NAME_TIMEOUT, Settings
from app.publishers.pinterest import PRODUCTION, SANDBOX
from app.store import Db
from app.store.users import get_secret, put_oauth_state, put_secret, take_oauth_state

AUTH_URL = "https://www.pinterest.com/oauth/"
# Only what the hub uses: pick a board, post pins, show which account is connected. Creating a pin needs
# boards:write as well (pins/create in Pinterest's v5 OpenAPI spec).
SCOPES = "boards:read,boards:write,pins:read,pins:write,user_accounts:read"
REFRESH_MARGIN = 24 * 3600
SECRET = "pinterest_tokens"
# Pinterest's developer guidelines forbid storing what the API returns, so the account and board names are
# read live (cached a few minutes in memory). Only the tokens and IDs the hub needs to post are kept.
NAME_TTL = 600
_names: dict[tuple[str, str | None], tuple[float, dict]] = {}
STORED_BY_OLDER_VERSIONS = ("username", "board_name")


class PinterestError(Exception):
    pass


def _http(client: httpx.Client | None):
    """The caller's client stays open for its next call; our own is closed after use."""
    return nullcontext(client) if client else httpx.Client(timeout=30)


def configured(settings: Settings) -> bool:
    return bool(settings.pinterest_app_id and settings.pinterest_app_secret)


def redirect_uri(settings: Settings) -> str:
    return f"{settings.hub_url.rstrip('/')}/api/pinterest/callback"


def api_base(settings: Settings) -> str:
    return SANDBOX if settings.pinterest_sandbox else PRODUCTION


def start_login(db: Db, settings: Settings) -> str:
    if not configured(settings):
        raise PinterestError("PINTEREST_APP_ID or PINTEREST_APP_SECRET is not set")
    state = secrets.token_urlsafe(24)
    put_oauth_state(db.client, state, db.uid, "pinterest")
    query = {"client_id": settings.pinterest_app_id, "redirect_uri": redirect_uri(settings),
             "response_type": "code", "scope": SCOPES, "state": state}
    return f"{AUTH_URL}?{urlencode(query)}"


def _token_request(settings: Settings, client: httpx.Client, form: dict) -> dict:
    resp = client.post(f"{api_base(settings)}/oauth/token", data=form,
                       auth=(settings.pinterest_app_id or "", settings.pinterest_app_secret or ""))
    try:
        data = resp.json()
    except ValueError:
        data = {}
    if resp.status_code >= 400 or "access_token" not in data:
        raise PinterestError(f"pinterest token request failed ({resp.status_code}): {data.get('message', '')}".rstrip(": "))
    return data


def _tokens(db: Db, settings: Settings) -> dict:
    """The person's login, only when it was made in the environment the hub uses now."""
    tokens = get_secret(db, SECRET)
    if not tokens.get("refresh_token") or tokens.get("sandbox") != settings.pinterest_sandbox:
        return {}
    return {k: v for k, v in tokens.items() if k not in STORED_BY_OLDER_VERSIONS}  # dropped on the next save


def finish_login(db: Db, settings: Settings, code: str, state: str, client: httpx.Client) -> None:
    if take_oauth_state(db.client, state, "pinterest") != db.uid:  # one use only, 15 minutes, same person
        raise PinterestError("login state doesn't match; start the connection again from Ajustes")
    data = _token_request(settings, client, {"grant_type": "authorization_code", "code": code,
                                             "redirect_uri": redirect_uri(settings)})
    put_secret(db, SECRET, {
        "access_token": data["access_token"], "refresh_token": data.get("refresh_token"),
        "expires_at": time.time() + int(data.get("expires_in", 0)), "sandbox": settings.pinterest_sandbox,
    })


def access_token(db: Db, settings: Settings, client: httpx.Client | None = None) -> str:
    """A valid access token, renewed first when it's about to expire."""
    tokens = _tokens(db, settings)
    if not tokens:
        raise PinterestError("Pinterest isn't connected; connect it again in Ajustes")
    if time.time() < tokens["expires_at"] - REFRESH_MARGIN:
        return tokens["access_token"]
    with _http(client) as c:
        try:
            data = _token_request(settings, c, {"grant_type": "refresh_token", "refresh_token": tokens["refresh_token"]})
        except PinterestError as exc:
            if "(400)" in str(exc) or "(401)" in str(exc):  # expired or revoked: Ajustes shows it as disconnected
                disconnect(db)
                raise PinterestError("the Pinterest connection expired; connect it again in Ajustes") from exc
            raise
    put_secret(db, SECRET, {**tokens, "access_token": data["access_token"],
                            "refresh_token": data.get("refresh_token") or tokens["refresh_token"],
                            "expires_at": time.time() + int(data.get("expires_in", 0))})
    return data["access_token"]


def boards(db: Db, settings: Settings, client: httpx.Client | None = None) -> list[dict]:
    token = access_token(db, settings, client)
    out, bookmark = [], None
    with _http(client) as c:
        for _ in range(20):  # the sandbox can return empty pages with a bookmark, so keep paging
            params = {"page_size": 250, **({"bookmark": bookmark} if bookmark else {})}
            resp = c.get(f"{api_base(settings)}/boards", params=params, headers={"Authorization": f"Bearer {token}"})
            if resp.status_code == 403 and "PINNER_DATA_ACCESS_DENIED" in resp.text:  # shown as is in Ajustes
                raise PinterestError("O Pinterest só libera esta conta para o app se ela for uma conta comercial. "
                                     "Mude para conta comercial no Pinterest e tente de novo.")
            if resp.status_code >= 400:
                raise PinterestError(f"pinterest boards request failed ({resp.status_code})")
            data = resp.json()
            out += [{"id": str(b["id"]), "name": b.get("name", "")} for b in data.get("items", [])]
            bookmark = data.get("bookmark")
            if not bookmark:
                break
    return out


def set_board(db: Db, settings: Settings, board_id: str, client: httpx.Client | None = None) -> None:
    board = next((b for b in boards(db, settings, client) if b["id"] == board_id), None)
    if board is None:
        raise PinterestError("that's not one of your boards; pick one from the list")
    put_secret(db, SECRET, {**_tokens(db, settings), "board_id": board["id"]})


def connection(db: Db, settings: Settings) -> dict:
    tokens = _tokens(db, settings)
    return {"connected": bool(tokens), "board_id": tokens.get("board_id")}


def names(db: Db, settings: Settings, client: httpx.Client | None = None) -> dict:
    """The account's and the chosen board's names, read from Pinterest; None for what can't be read."""
    tokens = _tokens(db, settings)
    out = {"username": None, "board_name": None}
    if not tokens:
        return out
    key = (db.uid, tokens.get("board_id"))
    hit = _names.get(key)
    if hit and time.time() - hit[0] < NAME_TTL:
        return hit[1]
    try:
        headers = {"Authorization": f"Bearer {access_token(db, settings, client)}"}
        with _http(client) as c:
            resp = c.get(f"{api_base(settings)}/user_account", headers=headers, timeout=NAME_TIMEOUT)
            out["username"] = (resp.json() if resp.status_code < 400 else {}).get("username")
            if tokens.get("board_id"):
                resp = c.get(f"{api_base(settings)}/boards/{tokens['board_id']}", headers=headers, timeout=NAME_TIMEOUT)
                out["board_name"] = (resp.json() if resp.status_code < 400 else {}).get("name")
    except (PinterestError, httpx.HTTPError, ValueError):
        return out
    if out["username"]:
        _names[key] = (time.time(), out)
    return out


def disconnect(db: Db) -> None:
    for key in [k for k in _names if k[0] == db.uid]:
        del _names[key]
    put_secret(db, SECRET, None)
