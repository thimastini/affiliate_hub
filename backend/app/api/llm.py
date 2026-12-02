from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator
from app.auth import current_db
from app.config import Settings, get_settings
from app.services.copywriter import free_availability, llm_config
from app.store import Db, drafts
from app.store.records import LlmCall
from app.store.users import get_setting, put_setting
from app.timeutil import now_utc

router = APIRouter()
ACK_KEY = "llm_alert_ack_at"
ALERT_WINDOW = 200  # shortcut: the alert counts at most the latest 200 calls since the last ack


@router.get("/settings/llm")
def get_llm_settings(db: Db = Depends(current_db), settings: Settings = Depends(get_settings)):
    # Report whether the key is set; never its value.
    return {**llm_config(db), "api_key": "configured" if settings.openrouter_api_key else "missing"}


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
def put_llm_settings(body: LlmSettings, db: Db = Depends(current_db),
                     settings: Settings = Depends(get_settings)):
    put_setting(db, "llm", body.model_dump())
    return get_llm_settings(db, settings)


def _call_dict(c: LlmCall) -> dict:
    return {
        "id": c.id, "draft_id": c.draft_id, "model": c.model, "pool": c.pool, "ok": c.ok, "error": c.error,
        "latency_ms": c.latency_ms, "cost": c.cost, "created_at": c.created_at,
    }


@router.get("/llm/status")
def status(db: Db = Depends(current_db)):
    ack = get_setting(db, ACK_KEY)
    since = datetime.fromisoformat(ack["at"]) if ack else None
    calls = drafts.llm_calls(db, limit=ALERT_WINDOW, since=since)
    # Alert on falling back to the template, and on paid copy while free models are meant to write it.
    free_on = llm_config(db)["free_enabled"]
    events = [c for c in calls if c.pool == "template" or (free_on and c.pool == "paid" and c.ok)]
    recent = drafts.llm_calls(db, limit=20)
    return {
        "alert": {
            "count": len(events),
            "paid": sum(e.pool == "paid" for e in events),
            "template": sum(e.pool == "template" for e in events),
            "last_error": next((e.error for e in events if e.error), None),
            "since": since,
        },
        "recent": [_call_dict(c) for c in recent],
        "free": free_availability(db),
    }


@router.post("/llm/ack")
def ack(db: Db = Depends(current_db)):
    put_setting(db, ACK_KEY, {"at": now_utc().isoformat()})
    return status(db)
