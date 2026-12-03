import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse

from app.config import Settings, get_settings
from app.auth import current_db, signed_in_db
from app.store import Db
from app.services import integrations, threads

router = APIRouter()


def get_http() -> httpx.Client:
    return httpx.Client(timeout=30)


def _status(db: Db, settings: Settings, http: httpx.Client | None = None) -> dict:
    return {
        "enabled": integrations.enabled(db, "threads"),
        "configured": threads.configured(settings),
        "redirect_uri": threads.redirect_uri(settings),
        **threads.status(db),
        **threads.names(db, http),
    }


@router.get("/threads/connect")
def connect(db: Db = Depends(current_db), settings: Settings = Depends(get_settings)):
    """Sends the browser to Threads' login; Threads brings it back to /api/threads/callback."""
    try:
        return RedirectResponse(threads.start_login(db, settings), status_code=307)
    except threads.ThreadsError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get("/threads/callback")
def callback(code: str | None = None, state: str | None = None, error: str | None = None,
             db: Db | None = Depends(signed_in_db), settings: Settings = Depends(get_settings),
             http: httpx.Client = Depends(get_http)):
    if db is None:  # the session ended during the connect: back to the hub, which asks to sign in
        return RedirectResponse("/ajustes/integracoes?threads=failed#threads", status_code=303)
    if error or not code:
        return RedirectResponse("/ajustes/integracoes?threads=cancelled#threads", status_code=303)
    try:
        threads.finish_login(db, settings, code, state or "", http)
    except (threads.ThreadsError, httpx.HTTPError, KeyError):
        return RedirectResponse("/ajustes/integracoes?threads=failed#threads", status_code=303)
    return RedirectResponse("/ajustes/integracoes?threads=connected#threads", status_code=303)


@router.post("/threads/disconnect")
def disconnect(db: Db = Depends(current_db)):
    threads.disconnect(db)
    return {"disconnected": True}
