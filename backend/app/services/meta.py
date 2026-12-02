"""Instagram and Facebook through our own Meta app, with one login (Facebook Login for Business).

The login configuration (App Dashboard) asks for the Instagram and Page permissions together; in Meta's
window each person picks their Instagram professional account and their Facebook Page. The token it gives
is a business system-user token, which by default never expires. A Meta app in development mode (Standard
Access) may publish to accounts with a role on the app, without App Review.

After the login the hub checks what it actually got, per channel: the account or Page, and the permission to
post on it (debug_token's granular_scopes). Tokens are kept in private settings and never returned by the API.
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
SECRET = "meta_tokens"
# The permission that lets the hub post on each channel's account.
PUBLISH_SCOPE = {"instagram": "instagram_content_publish", "facebook": "pages_manage_posts"}


class MetaError(Exception):
    pass


def configured(settings: Settings) -> bool:
    return bool(settings.meta_app_id and settings.meta_app_secret and settings.meta_config_id)


def redirect_uri(settings: Settings) -> str:
    return f"{settings.hub_url.rstrip('/')}/api/meta/callback"


def start_login(db: Db, settings: Settings) -> str:
    if not configured(settings):
        raise MetaError("META_APP_ID, META_APP_SECRET or META_CONFIG_ID is not set")
    state = secrets.token_urlsafe(24)
    put_oauth_state(db.client, state, db.uid, "meta")
    query = {"client_id": settings.meta_app_id, "config_id": settings.meta_config_id,
             "redirect_uri": redirect_uri(settings), "response_type": "code",
             "override_default_response_type": "true", "prompt": "login", "state": state}
    return f"{DIALOG_URL}?{urlencode(query)}"


def _json(resp: httpx.Response) -> dict:
    data = resp.json() if resp.content else {}
    if resp.status_code >= 400 or "error" in data:
        err = data.get("error") or {}
        raise MetaError(f"meta request failed: {err.get('message') if isinstance(err, dict) else err or resp.status_code}")
    return data


def _can_publish(scopes: list[dict], channel: str, asset_id: str) -> bool:
    """A granted permission covers an asset when it lists no target_ids (all assets) or lists this one."""
    for s in scopes:
        if s.get("scope") == PUBLISH_SCOPE[channel]:
            targets = s.get("target_ids")
            return not targets or asset_id in [str(t) for t in targets]
    return False


def _page(client: httpx.Client, token: str, scopes: list[dict]) -> dict | None:
    pages = _json(client.get(f"{GRAPH}/me/accounts", params={
        "fields": "id,name,access_token", "access_token": token})).get("data") or []
    if not pages:  # business tokens may list no accounts; read the Pages the permission names instead
        ids = next((s.get("target_ids") or [] for s in scopes if s.get("scope") == PUBLISH_SCOPE["facebook"]), [])
        pages = [_json(client.get(f"{GRAPH}/{i}", params={"fields": "id,name,access_token", "access_token": token}))
                 for i in ids[:1]]
    if not pages:
        return None
    p = pages[0]
    return {"page_id": str(p["id"]), "name": p.get("name"), "page_token": p.get("access_token"),
            "can_publish": bool(p.get("access_token")) and _can_publish(scopes, "facebook", str(p["id"]))}


def finish_login(db: Db, settings: Settings, code: str, state: str, client: httpx.Client) -> None:
    if take_oauth_state(db.client, state, "meta") != db.uid:  # one use only, 15 minutes, same person
        raise MetaError("login state doesn't match; start the connection again from Ajustes")
    token = _json(client.get(f"{GRAPH}/oauth/access_token", params={
        "client_id": settings.meta_app_id, "client_secret": settings.meta_app_secret,
        "redirect_uri": redirect_uri(settings), "code": code,
    }))
    access = token["access_token"]
    scopes = (_json(client.get(f"{GRAPH}/debug_token", params={
        "input_token": access, "access_token": f"{settings.meta_app_id}|{settings.meta_app_secret}"}))
        .get("data") or {}).get("granular_scopes") or []
    accounts = _json(client.get(f"{GRAPH}/me/assigned_instagram_accounts", params={
        "fields": "id,username", "access_token": access})).get("data") or []
    instagram = None
    if accounts:
        ig_id = str(accounts[0]["id"])
        instagram = {"user_id": ig_id, "username": accounts[0].get("username"),
                     "can_publish": _can_publish(scopes, "instagram", ig_id)}
    facebook = _page(client, access, scopes)
    expires_in = int(token.get("expires_in") or 0)  # 0: the token never expires
    put_secret(db, SECRET, {"access_token": access, "expires_at": time.time() + expires_in if expires_in else None,
                            "instagram": instagram, "facebook": facebook})


def _tokens(db: Db) -> dict:
    tokens = get_secret(db, SECRET)
    if tokens.get("expires_at") and time.time() >= tokens["expires_at"]:
        return {}
    return tokens


def channel_status(db: Db, channel: str) -> dict:
    """What a channel's tab shows: "ready", "not_connected" (no login yet), "missing" (not picked in the
    login) or "no_permission" (picked, but posting wasn't allowed). Names only; never a token."""
    tokens = get_secret(db, SECRET)
    if not tokens:
        return {"state": "not_connected", "name": None}
    if tokens.get("expires_at") and time.time() >= tokens["expires_at"]:
        return {"state": "expired", "name": None}
    asset = tokens.get(channel)
    if not asset:
        return {"state": "missing", "name": None}
    name = asset.get("username") if channel == "instagram" else asset.get("name")
    return {"state": "ready" if asset.get("can_publish") else "no_permission", "name": name}


def ready(db: Db, channel: str) -> bool:
    return channel_status(db, channel)["state"] == "ready"


def instagram_account(db: Db) -> tuple[str, str]:
    """(user ID, token) for publishing on Instagram."""
    tokens = _tokens(db)
    if not (tokens.get("instagram") or {}).get("can_publish"):
        raise MetaError("Instagram isn't connected; connect it in Ajustes")
    return tokens["instagram"]["user_id"], tokens["access_token"]


def facebook_page(db: Db) -> tuple[str, str]:
    """(Page ID, Page token) for publishing on Facebook."""
    page = _tokens(db).get("facebook") or {}
    if not page.get("can_publish"):
        raise MetaError("the Facebook Page isn't connected; connect it in Ajustes")
    return page["page_id"], page["page_token"]


def disconnect(db: Db) -> None:
    put_secret(db, SECRET, None)
