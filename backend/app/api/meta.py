import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse

from app.config import Settings, get_settings
from app.auth import current_db, signed_in_db
from app.store import Db
from app.services import integrations, meta

router = APIRouter()


def get_http() -> httpx.Client:
    return httpx.Client(timeout=30)


def _status(db: Db, settings: Settings, channel: str, http: httpx.Client | None = None) -> dict:
    return {
        "enabled": integrations.enabled(db, channel),
        "configured": meta.configured(settings),
        "redirect_uri": meta.redirect_uri(settings),
        **meta.channel_status(db, channel),
        **meta.names(db, channel, http),
    }


@router.get("/meta/connect")
def connect(db: Db = Depends(current_db), settings: Settings = Depends(get_settings)):
    """Sends the browser to Meta's login (Instagram and Facebook together); Meta brings it back to /api/meta/callback."""
    try:
        return RedirectResponse(meta.start_login(db, settings), status_code=307)
    except meta.MetaError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get("/meta/callback")
def callback(code: str | None = None, state: str | None = None, error: str | None = None,
             db: Db | None = Depends(signed_in_db), settings: Settings = Depends(get_settings),
             http: httpx.Client = Depends(get_http)):
    if db is None:  # the session ended during the connect: back to the hub, which asks to sign in
        return RedirectResponse("/ajustes/integracoes?meta=failed#instagram", status_code=303)
    if error or not code:
        return RedirectResponse("/ajustes/integracoes?meta=cancelled#instagram", status_code=303)
    try:
        meta.finish_login(db, settings, code, state or "", http)
    except meta.MetaError:
        return RedirectResponse("/ajustes/integracoes?meta=failed#instagram", status_code=303)
    return RedirectResponse("/ajustes/integracoes?meta=connected#instagram", status_code=303)


@router.post("/meta/disconnect")
def disconnect(db: Db = Depends(current_db), http: httpx.Client = Depends(get_http)):
    with http:
        meta.revoke(db, http)
    meta.disconnect(db)
    return {"disconnected": True}
