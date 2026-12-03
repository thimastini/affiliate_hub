import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from app.auth import current_db, signed_in_db
from app.config import Settings, get_settings
from app.services import integrations, pinterest
from app.store import Db

router = APIRouter()


def get_http() -> httpx.Client:
    return httpx.Client(timeout=30)


def _status(db: Db, settings: Settings, http: httpx.Client | None = None) -> dict:
    return {
        "enabled": integrations.enabled(db, "pinterest"),
        "configured": pinterest.configured(settings),
        "sandbox": settings.pinterest_sandbox,
        "redirect_uri": pinterest.redirect_uri(settings),
        **pinterest.connection(db, settings),
        **pinterest.names(db, settings, http),
    }


@router.get("/pinterest/connect")
def connect(db: Db = Depends(current_db), settings: Settings = Depends(get_settings)):
    """Sends the browser to Pinterest's login; Pinterest brings it back to /api/pinterest/callback."""
    try:
        return RedirectResponse(pinterest.start_login(db, settings), status_code=307)
    except pinterest.PinterestError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get("/pinterest/callback")
def callback(code: str | None = None, state: str | None = None, error: str | None = None,
             db: Db | None = Depends(signed_in_db), settings: Settings = Depends(get_settings),
             http: httpx.Client = Depends(get_http)):
    if db is None:  # the session ended during the connect: back to the hub, which asks to sign in
        return RedirectResponse("/ajustes/integracoes?pinterest=failed#pinterest", status_code=303)
    if error or not code:
        return RedirectResponse("/ajustes/integracoes?pinterest=cancelled#pinterest", status_code=303)
    try:
        with http:
            pinterest.finish_login(db, settings, code, state or "", http)
    except pinterest.PinterestError:
        return RedirectResponse("/ajustes/integracoes?pinterest=failed#pinterest", status_code=303)
    return RedirectResponse("/ajustes/integracoes?pinterest=connected#pinterest", status_code=303)


@router.get("/pinterest/boards")
def list_boards(db: Db = Depends(current_db), settings: Settings = Depends(get_settings)):
    try:
        return pinterest.boards(db, settings)
    except pinterest.PinterestError as exc:
        raise HTTPException(409, str(exc)) from exc


class BoardIn(BaseModel):
    board_id: str = Field(min_length=1, max_length=64)


@router.put("/pinterest/board")
def choose_board(body: BoardIn, db: Db = Depends(current_db), settings: Settings = Depends(get_settings)):
    try:
        pinterest.set_board(db, settings, body.board_id)
    except pinterest.PinterestError as exc:
        raise HTTPException(409, str(exc)) from exc
    return _status(db, settings)


@router.post("/pinterest/disconnect")
def disconnect(db: Db = Depends(current_db), settings: Settings = Depends(get_settings)):
    pinterest.disconnect(db)
    return _status(db, settings)
