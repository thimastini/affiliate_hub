from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_session
from app.models import Niche, Setting
from app.scheduler import JOBS, parse_cron, reschedule, saved_schedules
from app.services.drafts import posting_window

router = APIRouter()


def niche_dict(n: Niche) -> dict:
    return {"id": n.id, "name": n.name, "keywords": n.keywords, "enabled": n.enabled}


@router.get("/settings")
def get_all(session: Session = Depends(get_session), settings: Settings = Depends(get_settings)):
    # Only report whether secrets are set; never return their values.
    return {
        "niches": [niche_dict(n) for n in session.scalars(select(Niche).order_by(Niche.id))],
        "schedules": saved_schedules(session),
        "posting_window": posting_window(session),
        "connectors": {
            "shopee": "configured" if settings.shopee_app_id and settings.shopee_app_secret else "fixture",
            "telegram": "configured"
            if settings.telegram_bot_token and settings.telegram_channel_id
            else "missing",
            "pinterest": (
                "missing" if not (settings.pinterest_access_token and settings.pinterest_board_id)
                else "sandbox" if settings.pinterest_sandbox else "configured"
            ),
            "publish_enabled": settings.publish_enabled,
        },
    }


class NicheIn(BaseModel):
    id: int | None = None
    name: str = Field(min_length=1, max_length=100)
    keywords: list[str]
    enabled: bool = True


@router.put("/settings/niches")
def put_niches(body: list[NicheIn], session: Session = Depends(get_session)):
    for item in body:
        niche = session.get(Niche, item.id) if item.id else None
        if niche is None:
            niche = Niche()
            session.add(niche)
        niche.name = item.name.strip()
        niche.keywords = [k.strip() for k in item.keywords if k.strip()]
        niche.enabled = item.enabled
    session.commit()
    return [niche_dict(n) for n in session.scalars(select(Niche).order_by(Niche.id))]


def _save(session: Session, key: str, value: dict) -> None:
    row = session.get(Setting, key)
    if row is None:
        session.add(Setting(key=key, value=value))
    else:
        row.value = value
    session.commit()


@router.put("/settings/schedules")
def put_schedules(body: dict[str, str], request: Request, session: Session = Depends(get_session)):
    for name, cron in body.items():
        if name not in JOBS:
            raise HTTPException(422, f"unknown job {name!r}")
        try:
            parse_cron(cron)
        except ValueError as exc:
            raise HTTPException(422, f"invalid cron for {name}: {exc}") from exc
    current = saved_schedules(session)
    _save(session, "schedules", {**current, **body})
    scheduler = request.app.state.scheduler
    if scheduler:
        for name, cron in body.items():
            reschedule(scheduler, name, cron)
    return saved_schedules(session)


class Window(BaseModel):
    start_hour: int = Field(ge=0, le=23)
    end_hour: int = Field(ge=0, le=23)
    interval_minutes: int = Field(ge=5, le=24 * 60)

    @model_validator(mode="after")
    def _order(self):
        if self.end_hour < self.start_hour:
            raise ValueError("end_hour must be >= start_hour")
        return self


@router.put("/settings/posting-window")
def put_window(body: Window, session: Session = Depends(get_session)):
    _save(session, "posting_window", body.model_dump())
    return posting_window(session)
