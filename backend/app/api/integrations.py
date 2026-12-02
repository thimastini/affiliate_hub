from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.instagram import _status as instagram_status
from app.api.youtube import _status as youtube_status
from app.api.tiktok import _status as tiktok_status
from app.config import Settings, get_settings
from app.db import get_session
from app.services import integrations

router = APIRouter()


@router.get("/integrations")
def list_integrations(session: Session = Depends(get_session), settings: Settings = Depends(get_settings)):
    """Each integration's switch and setup state. Says whether secrets are set, never their values."""
    on = {name: integrations.enabled(session, name) for name in integrations.NAMES}
    return {
        "publish_enabled": settings.publish_enabled,
        "shopee": {"enabled": on["shopee"], "configured": bool(settings.shopee_app_id and settings.shopee_app_secret)},
        "telegram": {"enabled": on["telegram"],
                     "configured": bool(settings.telegram_bot_token and settings.telegram_channel_id)},
        "pinterest": {
            "enabled": on["pinterest"],
            "token": bool(settings.pinterest_access_token),
            "board": bool(settings.pinterest_board_id),
            "sandbox": settings.pinterest_sandbox,
        },
        "instagram": instagram_status(session, settings),
        "youtube": youtube_status(session, settings),
        "tiktok": tiktok_status(session, settings),
    }


class Switch(BaseModel):
    enabled: bool


@router.put("/integrations/{name}")
def switch(name: str, body: Switch, session: Session = Depends(get_session), settings: Settings = Depends(get_settings)):
    try:
        integrations.set_enabled(session, name, body.enabled)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc
    return list_integrations(session, settings)
