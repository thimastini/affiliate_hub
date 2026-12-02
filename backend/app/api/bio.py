from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator
from app.auth import current_db
from app.config import Settings, get_settings
from app.services import bio
from app.store import Db
from app.store.users import put_setting

router = APIRouter()


def _status(db: Db, settings: Settings, counts: dict[str, int] | None) -> dict:
    return {**bio.config(db), "enabled": bool(settings.bio_dir), "published": counts}


@router.get("/settings/bio")
def get_bio(db: Db = Depends(current_db), settings: Settings = Depends(get_settings)):
    return _status(db, settings, None)


class BioSettings(BaseModel):
    title: str = Field(min_length=1, max_length=60)
    subtitle: str = Field(max_length=160)
    whatsapp_url: str = Field(default="", max_length=300)
    telegram_url: str = Field(default="", max_length=300)
    public_url: str = Field(max_length=200)
    owner: str = Field(default="", max_length=120)
    contact_email: str = Field(default="", max_length=120, pattern=r"^$|^[^@\s<>\"']+@[^@\s<>\"']+\.[^@\s<>\"']+$")

    @field_validator("whatsapp_url", "telegram_url", "public_url")
    @classmethod
    def _https(cls, v: str) -> str:
        v = v.strip()
        if v and bio._https(v) is None:
            raise ValueError("must be an https:// link")
        return v


@router.put("/settings/bio")
def put_bio(body: BioSettings, db: Db = Depends(current_db), settings: Settings = Depends(get_settings)):
    put_setting(db, "bio", body.model_dump())
    bio.set_config(db, body.model_dump())
    return _status(db, settings, bio.refresh(db))


@router.post("/bio/publish")
def publish(db: Db = Depends(current_db), settings: Settings = Depends(get_settings)):
    return _status(db, settings, bio.refresh(db))
