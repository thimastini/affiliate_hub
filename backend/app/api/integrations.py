import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.api.meta import _status as meta_status
from app.api.pinterest import _status as pinterest_status
from app.api.youtube import _status as youtube_status
from app.api.threads import _status as threads_status
from app.api.tiktok import _status as tiktok_status
from app.config import Settings, get_settings
from app.auth import current_db
from app.store import Db
from app.services import formats, integrations, shopee, telegram

router = APIRouter()


def get_http() -> httpx.Client:
    return httpx.Client(timeout=20)


def _with_formats(db: Db, channel: str, status: dict) -> dict:
    return {**status, "formats": formats.allowed(db, channel), "supported": formats.SUPPORTED[channel]}


@router.get("/integrations")
def list_integrations(db: Db = Depends(current_db), settings: Settings = Depends(get_settings),
                      http: httpx.Client = Depends(get_http)):
    """Each integration's switch, setup state and formats. Says whether secrets are set, never their values."""
    on = {name: integrations.enabled(db, name) for name in integrations.NAMES}
    keys = shopee.status(db, settings)
    channel = telegram.channel(db, settings)
    return {
        "publish_enabled": settings.publish_enabled,
        "shopee": {"enabled": on["shopee"], "configured": keys["source"] is not None, "keys": keys},
        "telegram": _with_formats(db, "telegram", {
            "enabled": on["telegram"],
            "configured": bool(settings.telegram_bot_token and channel),
            "bot": telegram.bot_username(settings, http),
            "bot_configured": bool(settings.telegram_bot_token),
            "channel": {**telegram.names(channel, settings, http), "source": channel["source"]} if channel else None,
        }),
        "pinterest": _with_formats(db, "pinterest", pinterest_status(db, settings, http)),
        "instagram": _with_formats(db, "instagram", meta_status(db, settings, "instagram", http)),
        "facebook": _with_formats(db, "facebook", meta_status(db, settings, "facebook", http)),
        "threads": _with_formats(db, "threads", threads_status(db, settings, http)),
        "youtube": _with_formats(db, "youtube", youtube_status(db, settings, http)),
        "tiktok": _with_formats(db, "tiktok", tiktok_status(db, settings)),
    }


class Switch(BaseModel):
    enabled: bool


class ShopeeKeys(BaseModel):
    app_id: str = Field(min_length=1, max_length=64)
    secret: str = Field(min_length=1, max_length=256)


class Channel(BaseModel):
    channel: str = Field(min_length=1, max_length=128)


class Formats(BaseModel):
    formats: list[str] = Field(max_length=4)


@router.put("/integrations/shopee/keys")
def save_shopee_keys(body: ShopeeKeys, db: Db = Depends(current_db), settings: Settings = Depends(get_settings),
                     http: httpx.Client = Depends(get_http)):
    """Tests the keys with one search, then keeps them in the person's private settings."""
    try:
        shopee.save_keys(db, body.app_id, body.secret, client=http)
    except shopee.ShopeeKeysError as exc:
        raise HTTPException(422, str(exc)) from exc
    return list_integrations(db, settings, http)


@router.delete("/integrations/shopee/keys")
def remove_shopee_keys(db: Db = Depends(current_db), settings: Settings = Depends(get_settings),
                       http: httpx.Client = Depends(get_http)):
    shopee.remove_keys(db)
    return list_integrations(db, settings, http)


@router.put("/integrations/telegram/channel")
def connect_telegram(body: Channel, db: Db = Depends(current_db), settings: Settings = Depends(get_settings),
                     http: httpx.Client = Depends(get_http)):
    """Checks the hub's bot can post in the channel, then saves it as this person's channel."""
    try:
        telegram.connect(db, settings, body.channel, http)
    except (telegram.TelegramError, httpx.HTTPError) as exc:
        raise HTTPException(422, str(exc)) from exc
    return list_integrations(db, settings, http)


@router.delete("/integrations/telegram/channel")
def disconnect_telegram(db: Db = Depends(current_db), settings: Settings = Depends(get_settings),
                        http: httpx.Client = Depends(get_http)):
    telegram.disconnect(db)
    return list_integrations(db, settings, http)


@router.post("/integrations/telegram/test")
def test_telegram(db: Db = Depends(current_db), settings: Settings = Depends(get_settings),
                  http: httpx.Client = Depends(get_http)):
    try:
        telegram.send_test(db, settings, http)
    except (telegram.TelegramError, httpx.HTTPError) as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"sent": True}


@router.put("/integrations/{name}/formats")
def save_formats(name: str, body: Formats, db: Db = Depends(current_db), settings: Settings = Depends(get_settings),
                 http: httpx.Client = Depends(get_http)):
    try:
        formats.set_allowed(db, name, body.formats)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return list_integrations(db, settings, http)


@router.put("/integrations/{name}")
def switch(name: str, body: Switch, db: Db = Depends(current_db), settings: Settings = Depends(get_settings),
           http: httpx.Client = Depends(get_http)):
    try:
        integrations.set_enabled(db, name, body.enabled)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc
    return list_integrations(db, settings, http)
