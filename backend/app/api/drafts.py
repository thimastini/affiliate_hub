from datetime import datetime
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_session
from app.jobs.ingest import latest_offer
from app.llm.openrouter import OpenRouterClient
from app.models import Draft, Product, Program
from app.services import compose
from app.services.copywriter import CopyUnavailable, write_copy
from app.services.drafts import approve_draft
from app.timeutil import now_utc

router = APIRouter()
EDITABLE = ("pending", "approved", "failed")
PREVIEW_LINK = "https://s.shopee.com.br/…"


def get_llm_client(settings: Settings = Depends(get_settings)) -> OpenRouterClient | None:
    return OpenRouterClient(settings.openrouter_api_key) if settings.openrouter_api_key else None


def _store(session: Session, product: Product) -> str:
    return compose.store_name(session.get(Program, product.program_id).name)


def draft_dict(session: Session, d: Draft) -> dict:
    p = session.get(Product, d.product_id)
    effective, _ = compose.price_and_date(d, p, latest_offer(session, p.id))
    return {
        "id": d.id,
        "product_id": d.product_id,
        "product_title": p.title,
        "product_url": p.url,
        "price": p.price,
        "effective_price": effective,
        "price_override": d.price_override,
        "link_override": d.link_override,
        "channel": d.channel,
        "headline": d.headline,
        "text": d.text,
        "has_content": d.content is not None,
        "meta": (d.content or {}).get("meta"),
        "image_url": d.image_url,
        "status": d.status,
        "scheduled_for": d.scheduled_for,
        "approved_at": d.approved_at,
        "created_at": d.created_at,
    }


def get_draft(session: Session, draft_id: int) -> Draft:
    d = session.get(Draft, draft_id)
    if d is None:
        raise HTTPException(404, "draft not found")
    return d


def editable_draft(session: Session, draft_id: int) -> Draft:
    d = get_draft(session, draft_id)
    if d.status not in EDITABLE:
        raise HTTPException(409, f"draft is {d.status}")
    return d


@router.get("/drafts")
def list_drafts(status: str | None = None, session: Session = Depends(get_session)):
    stmt = select(Draft).order_by(Draft.scheduled_for.is_(None), Draft.scheduled_for, Draft.id.desc())
    if status:
        stmt = stmt.where(Draft.status == status)
    return [draft_dict(session, d) for d in session.scalars(stmt.limit(200))]


class DraftPatch(BaseModel):
    headline: str | None = Field(default=None, max_length=120)
    text: str | None = Field(default=None, max_length=600)  # Telegram captions max out at 1024
    scheduled_for: datetime | None = None
    price_override: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    link_override: str | None = Field(default=None, max_length=1000)

    @field_validator("link_override")
    @classmethod
    def _https(cls, v: str | None) -> str | None:
        if v is not None and not v.startswith("https://"):
            raise ValueError("link must start with https://")
        return v


@router.patch("/drafts/{draft_id}")
def patch_draft(draft_id: int, body: DraftPatch, session: Session = Depends(get_session)):
    d = editable_draft(session, draft_id)
    sent = body.model_fields_set
    for field in ("headline", "text"):
        if field in sent and body.__dict__[field] is not None:
            value = body.__dict__[field]
            if not value.strip():
                raise HTTPException(422, f"{field} cannot be empty")
            setattr(d, field, value)
    if body.scheduled_for is not None:
        d.scheduled_for = body.scheduled_for
    if "price_override" in sent:  # null clears the override
        d.price_override = body.price_override
        d.price_set_at = now_utc() if body.price_override is not None else None
    if "link_override" in sent:
        d.link_override = body.link_override
    session.commit()
    return draft_dict(session, d)


class Regenerate(BaseModel):
    pool: Literal["free", "paid"]


@router.post("/drafts/{draft_id}/regenerate")
def regenerate(
    draft_id: int,
    body: Regenerate,
    session: Session = Depends(get_session),
    llm: OpenRouterClient | None = Depends(get_llm_client),
):
    d = editable_draft(session, draft_id)
    try:
        write_copy(session, d, llm, mode=body.pool)
    except CopyUnavailable as exc:
        session.commit()  # keep the logged attempts
        name = "grátis" if body.pool == "free" else "pago"
        raise HTTPException(503, f"Nenhum modelo {name} respondeu ({exc}). O texto atual foi mantido.") from exc
    session.commit()
    return draft_dict(session, d)


class Approve(BaseModel):
    scheduled_for: datetime | None = None


@router.post("/drafts/{draft_id}/approve")
def approve(draft_id: int, body: Approve, session: Session = Depends(get_session)):
    editable_draft(session, draft_id)
    return draft_dict(session, approve_draft(session, draft_id, when=body.scheduled_for))


@router.post("/drafts/{draft_id}/reject")
def reject(draft_id: int, session: Session = Depends(get_session)):
    d = editable_draft(session, draft_id)
    d.status = "rejected"
    session.commit()
    return draft_dict(session, d)


@router.get("/drafts/{draft_id}/preview")
def preview(draft_id: int, session: Session = Depends(get_session)):
    d = get_draft(session, draft_id)
    p = session.get(Product, d.product_id)
    link = d.link_override or PREVIEW_LINK
    return {"html": compose.telegram_html(d, p, latest_offer(session, p.id), link, _store(session, p))}


@router.get("/drafts/{draft_id}/texts")
def texts(draft_id: int, session: Session = Depends(get_session)):
    d = get_draft(session, draft_id)
    p = session.get(Product, d.product_id)
    offer, store = latest_offer(session, p.id), _store(session, p)
    return {
        "telegram_html": compose.telegram_html(d, p, offer, d.link_override or PREVIEW_LINK, store),
        **compose.platform_texts(d, p, offer, store),
        "labels": compose.PLATFORM_LABELS,
    }
