import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse

from app.config import Settings, get_settings
from app.auth import current_db, signed_in_db
from app.store import Db
from app.services import instagram, integrations

router = APIRouter()


def get_http() -> httpx.Client:
    return httpx.Client(timeout=30)


def _status(db: Db, settings: Settings) -> dict:
    return {
        "enabled": integrations.enabled(db, "instagram"),
        "configured": instagram.configured(settings),
        "redirect_uri": instagram.redirect_uri(settings),
        **instagram.connection(db),
    }


@router.get("/instagram/connect")
def connect(db: Db = Depends(current_db), settings: Settings = Depends(get_settings)):
    """Sends the browser to Instagram's login; Instagram brings it back to /api/instagram/callback."""
    try:
        return RedirectResponse(instagram.start_login(db, settings), status_code=307)
    except instagram.InstagramError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get("/instagram/callback")
def callback(code: str | None = None, state: str | None = None, error: str | None = None,
             db: Db | None = Depends(signed_in_db), settings: Settings = Depends(get_settings),
             http: httpx.Client = Depends(get_http)):
    if db is None:  # the session ended during the connect: back to the hub, which asks to sign in
        return RedirectResponse("/ajustes?instagram=failed#instagram", status_code=303)
    if error or not code:
        return RedirectResponse("/ajustes?instagram=cancelled#instagram", status_code=303)
    try:
        instagram.finish_login(db, settings, code, state or "", http)
    except instagram.InstagramError:
        return RedirectResponse("/ajustes?instagram=failed#instagram", status_code=303)
    return RedirectResponse("/ajustes?instagram=connected#instagram", status_code=303)


@router.post("/instagram/disconnect")
def disconnect(db: Db = Depends(current_db), settings: Settings = Depends(get_settings)):
    instagram.disconnect(db)
    return _status(db, settings)
