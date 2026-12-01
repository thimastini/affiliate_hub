from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_session
from app.models import LlmCall, Setting
from app.services.copywriter import free_availability, llm_config
from app.timeutil import now_utc

router = APIRouter()
ACK_KEY = "llm_alert_ack_at"


def _save(session: Session, key: str, value: dict) -> None:
    row = session.get(Setting, key)
    if row is None:
        session.add(Setting(key=key, value=value))
    else:
        row.value = value
    session.commit()


@router.get("/settings/llm")
def get_llm_settings(session: Session = Depends(get_session), settings: Settings = Depends(get_settings)):
    # Report whether the key is set; never its value.
    return {**llm_config(session), "api_key": "configured" if settings.openrouter_api_key else "missing"}


class LlmSettings(BaseModel):
    free: list[str]
    paid: list[str]
    free_enabled: bool = False
    paid_enabled: bool = True
    paid_daily_cap: int = Field(ge=0, le=10_000)

    @field_validator("free", "paid")
    @classmethod
    def _ids(cls, v: list[str], info) -> list[str]:
        ids = [m.strip() for m in v]
        if any(not m or " " in m for m in ids):
            raise ValueError("model ids must be non-empty and have no spaces")
        # The spend cap and the alert rely on this: free ids end in ':free', paid ids never do.
        if info.field_name == "free" and any(not m.endswith(":free") for m in ids):
            raise ValueError("free models must end in ':free'")
        if info.field_name == "paid" and any(m.endswith(":free") for m in ids):
            raise ValueError("paid models can't end in ':free'")
        return ids


@router.put("/settings/llm")
def put_llm_settings(body: LlmSettings, session: Session = Depends(get_session),
                     settings: Settings = Depends(get_settings)):
    _save(session, "llm", body.model_dump())
    return get_llm_settings(session, settings)


def _call_dict(c: LlmCall) -> dict:
    return {
        "id": c.id, "draft_id": c.draft_id, "model": c.model, "pool": c.pool, "ok": c.ok, "error": c.error,
        "latency_ms": c.latency_ms, "cost": c.cost, "created_at": c.created_at,
    }


@router.get("/llm/status")
def status(session: Session = Depends(get_session)):
    ack = session.get(Setting, ACK_KEY)
    since = datetime.fromisoformat(ack.value["at"]) if ack else None
    # Alert on falling back to the template, and on paid copy while free models are meant to write it.
    alerting = LlmCall.pool == "template"
    if llm_config(session)["free_enabled"]:
        alerting = or_(and_(LlmCall.pool == "paid", LlmCall.ok), alerting)
    stmt = select(LlmCall).where(alerting).order_by(LlmCall.id.desc())
    if since:
        stmt = stmt.where(LlmCall.created_at > since)
    events = session.scalars(stmt).all()
    recent = session.scalars(select(LlmCall).order_by(LlmCall.id.desc()).limit(20)).all()
    return {
        "alert": {
            "count": len(events),
            "paid": sum(e.pool == "paid" for e in events),
            "template": sum(e.pool == "template" for e in events),
            "last_error": next((e.error for e in events if e.error), None),
            "since": since,
        },
        "recent": [_call_dict(c) for c in recent],
        "free": free_availability(session),
    }


@router.post("/llm/ack")
def ack(session: Session = Depends(get_session)):
    _save(session, ACK_KEY, {"at": now_utc().isoformat()})
    return status(session)
