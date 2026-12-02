import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from app.auth import SESSION_COOKIE, current_db, forget
from app.config import Settings, get_settings
from app.services import account
from app.store import Db
from app.store.users import user

router = APIRouter()


def get_http() -> httpx.Client:
    return httpx.Client(timeout=10)


class Confirm(BaseModel):
    email: str = Field(max_length=320)


@router.post("/account/delete", status_code=204)
def delete_account(body: Confirm, request: Request, response: Response, db: Db = Depends(current_db),
                   settings: Settings = Depends(get_settings), http: httpx.Client = Depends(get_http)):
    """Deletes the signed-in person's account and everything in it. They type their e-mail to confirm."""
    if body.email.strip().lower() != (user(db).get("email") or "").lower():
        raise HTTPException(422, "Digite o e-mail desta conta para confirmar.")
    with http:
        account.delete(db, settings, http, request.app.state.scheduler)
    forget(request.cookies.get(SESSION_COOKIE, ""))
    response.delete_cookie(SESSION_COOKIE, path="/")
