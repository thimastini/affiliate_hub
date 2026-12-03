import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse

from app.config import Settings, get_settings
from app.auth import current_db, signed_in_db
from app.store import Db
from app.services import youtube, integrations

router = APIRouter()


def get_http() -> httpx.Client:
    return httpx.Client(timeout=30)


def _status(db: Db, settings: Settings, http: httpx.Client | None = None) -> dict:
    return {
        "enabled": integrations.enabled(db, "youtube"),
        "configured": youtube.configured(settings),
        "redirect_uri": youtube.redirect_uri(settings),
        **youtube.connection(db),
        **youtube.names(db, settings, http),
    }


@router.get("/youtube/connect")
def connect(db: Db = Depends(current_db), settings: Settings = Depends(get_settings)):
    """Sends the browser to Google's login; Google brings it back to /api/youtube/callback."""
    try:
        return RedirectResponse(youtube.start_login(db, settings), status_code=307)
    except youtube.YouTubeError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get("/youtube/callback")
def callback(code: str | None = None, state: str | None = None, error: str | None = None,
             db: Db | None = Depends(signed_in_db), settings: Settings = Depends(get_settings),
             http: httpx.Client = Depends(get_http)):
    if db is None:  # the session ended during the connect: back to the hub, which asks to sign in
        return RedirectResponse("/ajustes/integracoes?youtube=failed#youtube", status_code=303)
    if error or not code:
        return RedirectResponse("/ajustes/integracoes?youtube=cancelled#youtube", status_code=303)
    try:
        youtube.finish_login(db, settings, code, state or "", http)
    except youtube.YouTubeError:
        return RedirectResponse("/ajustes/integracoes?youtube=failed#youtube", status_code=303)
    return RedirectResponse("/ajustes/integracoes?youtube=connected#youtube", status_code=303)


@router.post("/youtube/disconnect")
def disconnect(db: Db = Depends(current_db), settings: Settings = Depends(get_settings),
               http: httpx.Client = Depends(get_http)):
    with http:
        youtube.revoke(db, http)  # YouTube's policies: revoke at Google, not only forget the token
    youtube.disconnect(db)
    return _status(db, settings)
