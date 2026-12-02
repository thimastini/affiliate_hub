import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_session
from app.services import instagram, integrations

router = APIRouter()


def get_http() -> httpx.Client:
    return httpx.Client(timeout=30)


def _status(session: Session, settings: Settings) -> dict:
    return {
        "enabled": integrations.enabled(session, "instagram"),
        "configured": bool(settings.instagram_app_id and settings.instagram_app_secret),
        "redirect_uri": instagram.redirect_uri(settings),
        **instagram.connection(session),
    }


@router.get("/instagram/connect")
def connect(session: Session = Depends(get_session), settings: Settings = Depends(get_settings)):
    """Sends the browser to Instagram's login; Instagram brings it back to /api/instagram/callback."""
    try:
        return RedirectResponse(instagram.start_login(session, settings), status_code=307)
    except instagram.InstagramError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get("/instagram/callback")
def callback(code: str | None = None, state: str | None = None, error: str | None = None,
             session: Session = Depends(get_session), settings: Settings = Depends(get_settings),
             http: httpx.Client = Depends(get_http)):
    if error or not code:
        return RedirectResponse("/ajustes?instagram=cancelled#instagram", status_code=303)
    try:
        instagram.finish_login(session, settings, code, state or "", http)
    except instagram.InstagramError:
        return RedirectResponse("/ajustes?instagram=failed#instagram", status_code=303)
    return RedirectResponse("/ajustes?instagram=connected#instagram", status_code=303)


@router.post("/instagram/disconnect")
def disconnect(session: Session = Depends(get_session), settings: Settings = Depends(get_settings)):
    instagram.disconnect(session)
    return _status(session, settings)
