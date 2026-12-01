from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.jobs.ingest import latest_offer
from app.models import Draft, Product, Program
from app.services import compose
from app.services.drafts import approve_draft

router = APIRouter()
EDITABLE = ("pending", "approved", "failed")
PREVIEW_LINK = "https://s.shopee.com.br/…"


def draft_dict(session: Session, d: Draft) -> dict:
    p = session.get(Product, d.product_id)
    return {
        "id": d.id,
        "product_id": d.product_id,
        "product_title": p.title,
        "price": p.price,
        "channel": d.channel,
        "text": d.text,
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


@router.get("/drafts")
def list_drafts(status: str | None = None, session: Session = Depends(get_session)):
    stmt = select(Draft).order_by(Draft.scheduled_for.is_(None), Draft.scheduled_for, Draft.id.desc())
    if status:
        stmt = stmt.where(Draft.status == status)
    return [draft_dict(session, d) for d in session.scalars(stmt.limit(200))]


class DraftPatch(BaseModel):
    text: str | None = Field(default=None, max_length=600)  # Telegram captions max out at 1024
    scheduled_for: datetime | None = None


@router.patch("/drafts/{draft_id}")
def patch_draft(draft_id: int, body: DraftPatch, session: Session = Depends(get_session)):
    d = get_draft(session, draft_id)
    if d.status not in EDITABLE:
        raise HTTPException(409, f"draft is {d.status}")
    if body.text is not None:
        if not body.text.strip():
            raise HTTPException(422, "text cannot be empty")
        d.text = body.text
    if body.scheduled_for is not None:
        d.scheduled_for = body.scheduled_for
    session.commit()
    return draft_dict(session, d)


class Approve(BaseModel):
    scheduled_for: datetime | None = None


@router.post("/drafts/{draft_id}/approve")
def approve(draft_id: int, body: Approve, session: Session = Depends(get_session)):
    d = get_draft(session, draft_id)
    if d.status not in EDITABLE:
        raise HTTPException(409, f"draft is {d.status}")
    return draft_dict(session, approve_draft(session, draft_id, when=body.scheduled_for))


@router.post("/drafts/{draft_id}/reject")
def reject(draft_id: int, session: Session = Depends(get_session)):
    d = get_draft(session, draft_id)
    if d.status not in EDITABLE:
        raise HTTPException(409, f"draft is {d.status}")
    d.status = "rejected"
    session.commit()
    return draft_dict(session, d)


@router.get("/drafts/{draft_id}/preview")
def preview(draft_id: int, session: Session = Depends(get_session)):
    d = get_draft(session, draft_id)
    p = session.get(Product, d.product_id)
    store = compose.store_name(session.get(Program, p.program_id).name)
    link = d.link_override or PREVIEW_LINK
    return {"html": compose.telegram_html(d, p, latest_offer(session, p.id), link, store)}
