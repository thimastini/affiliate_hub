import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_session
from app.services import tiktok

router = APIRouter()


def get_http() -> httpx.Client:
    return httpx.Client(timeout=30)


def _status(session: Session, settings: Settings) -> dict:
    return {
        **tiktok.settings(session),  # enabled + the chosen mode (inbox | upload_post)
        "inbox": {
            "configured": bool(settings.tiktok_client_key and settings.tiktok_client_secret),
            "redirect_uri": tiktok.redirect_uri(settings),
            **tiktok.connection(session),
        },
        "upload_post": {"configured": bool(settings.upload_post_api_key and settings.upload_post_user)},
    }


@router.get("/tiktok/status")
def status(session: Session = Depends(get_session), settings: Settings = Depends(get_settings)):
    return _status(session, settings)


class Mode(BaseModel):
    mode: str


@router.put("/settings/tiktok")
def set_mode(body: Mode, session: Session = Depends(get_session), settings: Settings = Depends(get_settings)):
    try:
        tiktok.set_mode(session, body.mode)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return _status(session, settings)


@router.get("/tiktok/connect")
def connect(session: Session = Depends(get_session), settings: Settings = Depends(get_settings)):
    """Sends the browser to TikTok's login; TikTok brings it back to /api/tiktok/callback."""
    try:
        return RedirectResponse(tiktok.start_login(session, settings), status_code=307)
    except tiktok.TikTokError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get("/tiktok/callback")
def callback(code: str | None = None, state: str | None = None, error: str | None = None,
             session: Session = Depends(get_session), settings: Settings = Depends(get_settings),
             http: httpx.Client = Depends(get_http)):
    if error or not code:
        return RedirectResponse("/ajustes?tiktok=cancelled#tiktok", status_code=303)
    try:
        tiktok.finish_login(session, settings, code, state or "", http)
    except tiktok.TikTokError:
        return RedirectResponse("/ajustes?tiktok=failed#tiktok", status_code=303)
    return RedirectResponse("/ajustes?tiktok=connected#tiktok", status_code=303)


@router.post("/tiktok/disconnect")
def disconnect(session: Session = Depends(get_session), settings: Settings = Depends(get_settings)):
    tiktok.disconnect(session)
    return _status(session, settings)
