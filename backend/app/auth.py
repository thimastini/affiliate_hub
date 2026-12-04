"""Who is calling: the database and the signed-in person's store.

Sign-in gives the browser a Firebase session cookie (HttpOnly, SameSite=Lax). Every /api route except
/api/session and /api/health needs it; only allow-listed emails get in, and data-changing requests must
come from the hub itself (Origin check against HUB_URL), so another site can't act for the person.
"""

import hashlib
import os
import time
from functools import lru_cache
from pathlib import Path

import firebase_admin
from fastapi import Depends, HTTPException, Request
from firebase_admin import auth

from app.config import Settings, get_settings
from app.store import Db, docs

SESSION_COOKIE = "__session"
CACHE_SECONDS = 5 * 60  # a checked cookie is trusted this long without asking Firebase again
WRITES = {"POST", "PUT", "PATCH", "DELETE"}
_checked: dict[str, tuple[float, dict]] = {}  # sha256(cookie) -> (when it expires, its claims)


@lru_cache
def get_db() -> docs.Client:
    """The one SQLite file: DATABASE_PATH, or store.db in the data folder (hub.db there is the old pre-Firestore file)."""
    settings = get_settings()
    path = Path(settings.database_path or Path(settings.data_dir) / "store.db")
    path.parent.mkdir(parents=True, exist_ok=True)
    return docs.Client(path)


def project_id() -> str:
    """The Firebase project: GOOGLE_CLOUD_PROJECT (production, dev), or GCLOUD_PROJECT (firebase emulators:exec)."""
    return os.environ.get("GOOGLE_CLOUD_PROJECT") or os.environ["GCLOUD_PROJECT"]


@lru_cache
def firebase_app() -> firebase_admin.App:
    """The Admin SDK for that project. FIREBASE_AUTH_EMULATOR_HOST points it at the emulator."""
    project = project_id()
    guard_emulator(project)
    return firebase_admin.initialize_app(options={"projectId": project})


def emulated() -> bool:
    return bool(os.environ.get("FIREBASE_AUTH_EMULATOR_HOST"))


def guard_emulator(project: str) -> None:
    """The Auth emulator accepts unsigned tokens: never let it stand in for a real project."""
    if emulated() and not project.startswith("demo-"):
        raise RuntimeError(f"FIREBASE_AUTH_EMULATOR_HOST is set but the project {project!r} is real")


def allowed(email: str | None, settings: Settings) -> bool:
    wanted = {e.strip().lower() for e in settings.allowed_emails.split(",") if e.strip()}
    return bool(email) and email.lower() in wanted


def check_origin(request: Request, settings: Settings) -> None:
    """Browsers send Origin on cross-site writes; a write from anywhere but the hub is refused."""
    origin = request.headers.get("origin")
    if request.method in WRITES and origin and origin.rstrip("/") != settings.hub_url.rstrip("/"):
        raise HTTPException(403, "request from another site")


def _key(cookie: str) -> str:
    return hashlib.sha256(cookie.encode()).hexdigest()


def session_claims(cookie: str) -> dict:
    now = time.time()
    hit = _checked.get(_key(cookie))
    if hit and hit[0] > now:
        return hit[1]
    try:
        claims = auth.verify_session_cookie(cookie, check_revoked=True, app=firebase_app())
    except (auth.InvalidSessionCookieError, auth.RevokedSessionCookieError, auth.UserDisabledError,
            auth.UserNotFoundError, ValueError):  # UserNotFound: the account was deleted
        raise HTTPException(401, "sign in again") from None
    for key in [k for k, (until, _) in list(_checked.items()) if until <= now]:  # other requests add meanwhile
        del _checked[key]
    _checked[_key(cookie)] = (now + CACHE_SECONDS, claims)
    return claims


def forget(cookie: str) -> None:
    _checked.pop(_key(cookie), None)


def current_db(request: Request, client: docs.Client = Depends(get_db),
               settings: Settings = Depends(get_settings)) -> Db:
    check_origin(request, settings)
    cookie = request.cookies.get(SESSION_COOKIE)
    if not cookie:
        raise HTTPException(401, "sign in first")
    claims = session_claims(cookie)
    if not allowed(claims.get("email"), settings):  # taken off the list: the gate asks to sign in again
        raise HTTPException(401, "this account isn't allowed in anymore")
    request.state.claims = claims
    return Db(client, claims["uid"])


def signed_in_db(request: Request, client: docs.Client = Depends(get_db),
                 settings: Settings = Depends(get_settings)) -> Db | None:
    """For pages the browser lands on (OAuth returns): no session means None, not a JSON error."""
    try:
        return current_db(request, client, settings)
    except HTTPException:
        return None
