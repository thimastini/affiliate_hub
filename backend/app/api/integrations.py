from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.instagram import _status as instagram_status
from app.api.youtube import _status as youtube_status
from app.api.tiktok import _status as tiktok_status
from app.config import Settings, get_settings
from app.auth import current_db
from app.store import Db
from app.services import integrations

router = APIRouter()


@router.get("/integrations")
def list_integrations(db: Db = Depends(current_db), settings: Settings = Depends(get_settings)):
    """Each integration's switch and setup state. Says whether secrets are set, never their values."""
    on = {name: integrations.enabled(db, name) for name in integrations.NAMES}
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
        "instagram": instagram_status(db, settings),
        "youtube": youtube_status(db, settings),
        "tiktok": tiktok_status(db, settings),
    }


class Switch(BaseModel):
    enabled: bool


@router.put("/integrations/{name}")
def switch(name: str, body: Switch, db: Db = Depends(current_db), settings: Settings = Depends(get_settings)):
    try:
        integrations.set_enabled(db, name, body.enabled)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc
    return list_integrations(db, settings)
