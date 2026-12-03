import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from app.config import Settings, get_settings
from app.auth import current_db, signed_in_db
from app.store import Db
from app.services import tiktok

router = APIRouter()


def get_http() -> httpx.Client:
    return httpx.Client(timeout=30)


def _status(db: Db, settings: Settings) -> dict:
    return {
        **tiktok.settings(db),  # enabled + the chosen mode (direct | inbox)
        "inbox": {
            "configured": bool(settings.tiktok_client_key and settings.tiktok_client_secret),
            "redirect_uri": tiktok.redirect_uri(settings),
            **tiktok.connection(db),
        },
    }


@router.get("/tiktok/status")
def status(db: Db = Depends(current_db), settings: Settings = Depends(get_settings)):
    return _status(db, settings)


class Mode(BaseModel):
    mode: str


@router.put("/settings/tiktok")
def set_mode(body: Mode, db: Db = Depends(current_db), settings: Settings = Depends(get_settings)):
    try:
        tiktok.set_mode(db, body.mode)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return _status(db, settings)


@router.get("/tiktok/connect")
def connect(db: Db = Depends(current_db), settings: Settings = Depends(get_settings)):
    """Sends the browser to TikTok's login; TikTok brings it back to /api/tiktok/callback."""
    try:
        return RedirectResponse(tiktok.start_login(db, settings), status_code=307)
    except tiktok.TikTokError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get("/tiktok/callback")
def callback(code: str | None = None, state: str | None = None, error: str | None = None,
             db: Db | None = Depends(signed_in_db), settings: Settings = Depends(get_settings),
             http: httpx.Client = Depends(get_http)):
    if db is None:  # the session ended during the connect: back to the hub, which asks to sign in
        return RedirectResponse("/ajustes/integracoes?tiktok=failed#tiktok", status_code=303)
    if error or not code:
        return RedirectResponse("/ajustes/integracoes?tiktok=cancelled#tiktok", status_code=303)
    try:
        tiktok.finish_login(db, settings, code, state or "", http)
    except tiktok.TikTokError:
        return RedirectResponse("/ajustes/integracoes?tiktok=failed#tiktok", status_code=303)
    return RedirectResponse("/ajustes/integracoes?tiktok=connected#tiktok", status_code=303)


@router.post("/tiktok/disconnect")
def disconnect(db: Db = Depends(current_db), settings: Settings = Depends(get_settings),
               http: httpx.Client = Depends(get_http)):
    with http:
        tiktok.revoke(db, settings, http)
    tiktok.disconnect(db)
    return _status(db, settings)
