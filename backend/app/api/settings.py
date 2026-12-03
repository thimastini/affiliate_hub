import unicodedata

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, field_validator, model_validator
from app.auth import current_db
from app.config import Settings, get_settings
from app.scheduler import JOBS, parse_cron, saved_schedules, sync_user_jobs
from app.services import demo, integrations, music, pinterest, shopee
from app.services.drafts import posting_window
from app.store import Db, catalog
from app.store.records import Niche
from app.store.users import DEFAULT_DRAFTS_PER_DAY, put_setting, update_user, user

router = APIRouter()


def niche_dict(n: Niche) -> dict:
    return {"id": n.id, "name": n.name, "keywords": n.keywords, "enabled": n.enabled,
            "mood": n.mood or music.style_for(n.name)}


@router.get("/settings")
def get_all(db: Db = Depends(current_db), settings: Settings = Depends(get_settings)):
    # Only report whether secrets are set; never return their values.
    return {
        "niches": [niche_dict(n) for n in catalog.niches(db)],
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


MAX_NICHES = 50


class NicheIn(BaseModel):
    id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")
    name: str = Field(min_length=1, max_length=100)
    keywords: list[str]
    enabled: bool = True
    mood: str | None = None  # a key of music.STYLES; None: the default for the name

    @field_validator("mood")
    @classmethod
    def known_mood(cls, v: str | None) -> str | None:
        if v is not None and v not in music.STYLES:
            raise ValueError("unknown mood")
        return v


@router.put("/settings/niches")
def put_niches(body: list[NicheIn], db: Db = Depends(current_db)):
    """The person's full list of niches (ones left out are removed)."""
    if len(body) > MAX_NICHES:
        raise HTTPException(422, f"at most {MAX_NICHES} niches")
    catalog.save_niches(db, [Niche(id=item.id or "", name=item.name.strip(),
                                   keywords=[k.strip() for k in item.keywords if k.strip()], enabled=item.enabled,
                                   mood=item.mood)
                             for item in body])
    return [niche_dict(n) for n in catalog.niches(db)]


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
    """How many drafts a day the person reviews: a total across niches, shared in turns."""
    update_user(db, {"drafts_per_day": body.value})
    return {"drafts_per_day": body.value}
