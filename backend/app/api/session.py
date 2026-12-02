"""Signing in and out. The browser signs in with Google (Firebase), then trades the ID token for a cookie."""

import time
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from firebase_admin import auth
from google.cloud import firestore
from pydantic import BaseModel

from app.auth import SESSION_COOKIE, allowed, check_origin, current_db, emulated, firebase_app, forget, get_firestore
from app.config import Settings, get_settings
from app.scheduler import sync_user_jobs
from app.store import Db
from app.store.users import ensure_user

router = APIRouter()
SESSION_LENGTH = timedelta(days=14)
FRESH_SIGN_IN = 5 * 60  # only a sign-in from the last few minutes becomes a 14-day session


class SignIn(BaseModel):
    id_token: str


def _who(claims: dict) -> dict:
    return {"email": claims.get("email"), "name": claims.get("name")}


@router.post("/session")
def sign_in(body: SignIn, request: Request, response: Response,
            client: firestore.Client = Depends(get_firestore), settings: Settings = Depends(get_settings)):
    check_origin(request, settings)
    try:
        claims = auth.verify_id_token(body.id_token, app=firebase_app(), check_revoked=True)
    except (auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError, ValueError):
        raise HTTPException(401, "sign-in failed; try again") from None
    if time.time() - claims.get("auth_time", 0) > FRESH_SIGN_IN:
        raise HTTPException(401, "sign in again")
    # Google accounts are verified; the check keeps an unverified account with an allowed address out.
    if not allowed(claims.get("email"), settings) or not claims.get("email_verified"):
        raise HTTPException(403, "this account isn't allowed in")
    ensure_user(client, claims["uid"], claims["email"], claims.get("name"))
    sync_user_jobs(request.app.state.scheduler, client, claims["uid"], settings)
    cookie = auth.create_session_cookie(body.id_token, expires_in=SESSION_LENGTH, app=firebase_app())
    response.set_cookie(SESSION_COOKIE, cookie, max_age=int(SESSION_LENGTH.total_seconds()), httponly=True,
                        secure=not emulated(), samesite="lax", path="/")  # the emulator runs on plain http
    return _who(claims)


@router.get("/session")
def who_am_i(request: Request, db: Db = Depends(current_db)):
    return _who(request.state.claims)


@router.delete("/session", status_code=204)
def sign_out(request: Request, response: Response, db: Db = Depends(current_db)):
    auth.revoke_refresh_tokens(db.uid, app=firebase_app())  # the cookie stops working everywhere
    forget(request.cookies[SESSION_COOKIE])
    response.delete_cookie(SESSION_COOKIE, path="/")
