import unicodedata

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, model_validator
from app.auth import current_db
from app.config import Settings, get_settings
from app.scheduler import JOBS, parse_cron, saved_schedules, sync_user_jobs
from app.services import demo, integrations, music, pinterest, shopee
from app.services.drafts import posting_window
from app.store import Db, categories
from app.store.records import Category
from app.store.users import DEFAULT_DRAFTS_PER_DAY, put_setting, update_user, user

router = APIRouter()


def category_dict(c: Category, shared: dict) -> dict:
    """A person's category with the names from Shopee's shared list."""
    info = shared.get(c.id)
    name = info.name_pt if info else ""
    return {"id": c.id, "name": name, "gone": bool(info and info.gone_since), "enabled": c.enabled,
            "subcategories": [{"id": s, "name": shared[s].name_pt if s in shared else ""} for s in c.subcategories],
            "keywords": c.keywords, "mood": c.mood or music.style_for(name)}


def categories_out(db: Db) -> list[dict]:
    shared = categories.shared(db.client)
    return [category_dict(c, shared) for c in categories.of(db)]


@router.get("/settings")
def get_all(db: Db = Depends(current_db), settings: Settings = Depends(get_settings)):
    # Only report whether secrets are set; never return their values.
    return {
        "categories": categories_out(db),
        "moods": sorted(({"value": k, "label": s.name} for k, s in music.STYLES.items()),
                        key=lambda m: unicodedata.normalize("NFKD", m["label"]).lower()),  # Épico by the Es
        "schedules": saved_schedules(db),
        "posting_window": posting_window(db),
        "drafts_per_day": int(user(db).get("drafts_per_day") or DEFAULT_DRAFTS_PER_DAY),
        "connectors": {
            "shopee": "configured" if shopee.status(db, settings)["source"] else "fixture",  # own keys or the owner's
            "telegram": "configured"
            if settings.telegram_bot_token and settings.telegram_channel_id
            else "missing",
            "pinterest": (
                "missing" if not pinterest.connection(db, settings)["board_id"]
                else "sandbox" if settings.pinterest_sandbox else "configured"
            ),
            "publish_live": integrations.live(db),  # "Publicar de verdade" in Ajustes
        },
    }


@router.put("/settings/schedules")
def put_schedules(body: dict[str, str], request: Request, db: Db = Depends(current_db),
                  settings: Settings = Depends(get_settings)):
    for name, cron in body.items():
        if name not in JOBS:
            raise HTTPException(422, f"unknown job {name!r}")
        try:
            parse_cron(cron)
        except ValueError as exc:
            raise HTTPException(422, f"invalid cron for {name}: {exc}") from exc
    put_setting(db, "schedules", {**saved_schedules(db), **body})
    sync_user_jobs(request.app.state.scheduler, db.client, db.uid, settings)
    return saved_schedules(db)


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
def put_window(body: Window, db: Db = Depends(current_db)):
    put_setting(db, "posting_window", body.model_dump())
    return posting_window(db)


class DraftsPerDay(BaseModel):
    value: int = Field(ge=1, le=30)


class PublishLive(BaseModel):
    value: bool


@router.put("/settings/publish-live")
def put_publish_live(body: PublishLive, db: Db = Depends(current_db)):
    """The person's "Publicar de verdade" switch: off, approved posts are only simulated."""
    integrations.set_live(db, body.value)
    return {"publish_live": integrations.live(db)}


@router.delete("/demo-data")
def clear_demo_data(db: Db = Depends(current_db)):
    """Delete sample products, simulated posts and everything made from them; returns how many of each went."""
    return demo.clear(db)


@router.put("/settings/drafts-per-day")
def put_drafts_per_day(body: DraftsPerDay, db: Db = Depends(current_db)):
    """How many drafts a day the person reviews: a total across categories, shared in turns."""
    update_user(db, {"drafts_per_day": body.value})
    return {"drafts_per_day": body.value}
