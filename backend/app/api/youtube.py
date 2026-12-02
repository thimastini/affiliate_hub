import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_session
from app.services import youtube, integrations

router = APIRouter()


def get_http() -> httpx.Client:
    return httpx.Client(timeout=30)


def _status(session: Session, settings: Settings) -> dict:
    return {
        "enabled": integrations.enabled(session, "youtube"),
        "configured": youtube.configured(settings),
        "redirect_uri": youtube.redirect_uri(settings),
        **youtube.connection(session),
    }


@router.get("/youtube/connect")
def connect(session: Session = Depends(get_session), settings: Settings = Depends(get_settings)):
    """Sends the browser to Google's login; Google brings it back to /api/youtube/callback."""
    try:
        return RedirectResponse(youtube.start_login(session, settings), status_code=307)
    except youtube.YouTubeError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get("/youtube/callback")
def callback(code: str | None = None, state: str | None = None, error: str | None = None,
             session: Session = Depends(get_session), settings: Settings = Depends(get_settings),
             http: httpx.Client = Depends(get_http)):
    if error or not code:
        return RedirectResponse("/ajustes?youtube=cancelled#youtube", status_code=303)
    try:
        youtube.finish_login(session, settings, code, state or "", http)
    except youtube.YouTubeError:
        return RedirectResponse("/ajustes?youtube=failed#youtube", status_code=303)
    return RedirectResponse("/ajustes?youtube=connected#youtube", status_code=303)


@router.post("/youtube/disconnect")
def disconnect(session: Session = Depends(get_session), settings: Settings = Depends(get_settings)):
    youtube.disconnect(session)
    return _status(session, settings)
