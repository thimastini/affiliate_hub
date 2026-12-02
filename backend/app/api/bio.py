from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_session
from app.models import Setting
from app.services import bio

router = APIRouter()


def _status(session: Session, settings: Settings, counts: dict[str, int] | None) -> dict:
    return {**bio.config(session), "enabled": bool(settings.bio_dir), "published": counts}


@router.get("/settings/bio")
def get_bio(session: Session = Depends(get_session), settings: Settings = Depends(get_settings)):
    return _status(session, settings, None)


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
def put_bio(body: BioSettings, session: Session = Depends(get_session), settings: Settings = Depends(get_settings)):
    row = session.get(Setting, "bio")
    if row is None:
        session.add(Setting(key="bio", value=body.model_dump()))
    else:
        row.value = body.model_dump()
    session.commit()
    return _status(session, settings, bio.refresh(session))


@router.post("/bio/publish")
def publish(session: Session = Depends(get_session), settings: Settings = Depends(get_settings)):
    return _status(session, settings, bio.refresh(session))
