from datetime import datetime
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.connectors.base import Connector
from app.connectors.registry import get_connector
from app.db import get_session
from app.jobs.ingest import latest_offer
from app.llm.brief import SECTION_SCHEMAS
from app.llm.validate import normalize_hashtags
from app.llm.openrouter import OpenRouterClient
from app.models import Draft, LlmCall, Post, Product
from app.services import bio, compose, media
from app.services.copywriter import REGENERATE_DEADLINE, CopyUnavailable, write_copy
from app.services.drafts import approve_draft
from app.services.links import CHANNEL_CODES, MANUAL, LinkUnavailable, manual_link
from app.timeutil import now_utc

router = APIRouter()
EDITABLE = ("pending", "approved", "failed")
PREVIEW_LINK = "https://s.shopee.com.br/…"


def get_llm_client(settings: Settings = Depends(get_settings)) -> OpenRouterClient | None:
    return OpenRouterClient(settings.openrouter_api_key) if settings.openrouter_api_key else None


def get_link_connector(settings: Settings = Depends(get_settings)) -> Connector:
    return get_connector(settings)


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
        # What each platform tab edits; drafts without AI copy show the template text.
        "content": {k: v for k, v in compose.content_of(d, p).items() if k != "meta"},
        "meta": (d.content or {}).get("meta"),
        # What OpenRouter billed for this draft's copy, every attempt included (US$). None: nothing billed.
        "ai_cost": session.scalar(select(func.sum(LlmCall.cost)).where(LlmCall.draft_id == d.id, LlmCall.cost > 0)),
        "image_url": d.image_url,
        "media": [media.as_dict(m) for m in media.for_draft(session, d.id)],
        "status": d.status,
        "scheduled_for": d.scheduled_for,
        "approved_at": d.approved_at,
        # When a channel (the bot) actually published it; copies made by hand don't count.
        "published_at": session.scalar(
            select(func.max(Post.published_at)).where(
                Post.draft_id == d.id, func.coalesce(Post.external_post_id, "") != MANUAL
            )
        ) if d.status == "published" else None,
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


@router.get("/drafts/counts")
def draft_counts(session: Session = Depends(get_session)):
    """How many drafts each status tab holds."""
    rows = session.execute(select(Draft.status, func.count(Draft.id)).group_by(Draft.status)).all()
    return {status: n for status, n in rows}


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
    # Hand edits to a platform's copy: {"social": {"caption": "..."}}. Headline and hook use the fields above.
    content: dict[str, dict[str, str | list[str]]] | None = None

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
    if body.content:
        _edit_content(session, d, body.content)
    session.commit()
    if sent & {"headline", "price_override", "link_override"}:
        bio.refresh(session)  # name, price or link shown on the link-in-bio page
    return draft_dict(session, d)


def _edit_content(session: Session, d: Draft, edits: dict[str, dict[str, str | list[str]]]) -> None:
    product = session.get(Product, d.product_id)
    content = {k: dict(v) if isinstance(v, dict) else v for k, v in compose.content_of(d, product).items()}
    for section, fields in edits.items():
        schema = SECTION_SCHEMAS.get(section)
        if schema is None:
            raise HTTPException(422, f"unknown section {section!r}")
        for name, value in fields.items():
            rule = schema["properties"].get(name)
            if rule is None or (section == "message" and name in ("headline", "hook")):
                raise HTTPException(422, f"{section}.{name} can't be edited here")
            if rule["type"] == "string":
                if not isinstance(value, str) or not value.strip():
                    raise HTTPException(422, f"{section}.{name} cannot be empty")
                if len(value) > rule["maxLength"]:
                    raise HTTPException(422, f"{section}.{name} is longer than {rule['maxLength']} characters")
            else:
                if not isinstance(value, list):
                    raise HTTPException(422, f"{section}.{name} must be a list")
                value = normalize_hashtags([t for t in value if t.strip()])
                if len(value) > rule["maxItems"] + 5:
                    raise HTTPException(422, f"{section}.{name}: at most {rule['maxItems'] + 5} hashtags")
            content.setdefault(section, {})[name] = value
    content.setdefault("meta", {"model": None, "pool": "template", "prompt_version": None, "generated_at": None})
    d.content = content  # a new dict, so SQLAlchemy sees the JSON change
    if d.headline is None:  # a draft from before AI copy: its .text is still the raw product title
        d.headline, d.text = content["message"]["headline"], content["message"]["hook"]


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
        write_copy(session, d, llm, mode=body.pool, deadline_s=REGENERATE_DEADLINE)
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


class LinkRequest(BaseModel):
    channel: Literal[tuple(CHANNEL_CODES)]  # type: ignore[valid-type]


@router.post("/drafts/{draft_id}/links")
def copy_link(draft_id: int, body: LinkRequest, session: Session = Depends(get_session),
              connector: Connector = Depends(get_link_connector)):
    """The link to paste when the owner copies a platform's text (see services/links.py)."""
    d = get_draft(session, draft_id)
    if d.status in ("rejected", "expired"):
        raise HTTPException(409, f"draft is {d.status}")
    try:
        post = manual_link(session, d, body.channel, connector, now_utc())
    except LinkUnavailable as exc:
        raise HTTPException(409, str(exc)) from exc
    except Exception as exc:  # the program's API failed: say so instead of a bare 500
        raise HTTPException(502, f"Não foi possível gerar o link: {exc}") from exc
    if body.channel in bio.BIO_CHANNELS:
        bio.refresh(session)  # the item shows up on the link-in-bio page right away
    return {"link": post.link, "sub_id": post.sub_id, "number": post.id}


@router.get("/drafts/{draft_id}/preview")
def preview(draft_id: int, session: Session = Depends(get_session)):
    d = get_draft(session, draft_id)
    p = session.get(Product, d.product_id)
    link = d.link_override or PREVIEW_LINK
    return {"html": compose.telegram_html(d, p, latest_offer(session, p.id), link)}


@router.get("/drafts/{draft_id}/texts")
def texts(draft_id: int, session: Session = Depends(get_session)):
    d = get_draft(session, draft_id)
    p = session.get(Product, d.product_id)
    offer = latest_offer(session, p.id)
    return {
        "telegram_html": compose.telegram_html(d, p, offer, d.link_override or PREVIEW_LINK),
        "telegram_text": compose.telegram_text(d, p, offer, d.link_override or compose.LINK_PLACEHOLDER),
        "link": d.link_override or compose.LINK_PLACEHOLDER,
        "link_placeholder": compose.LINK_PLACEHOLDER,
        **compose.platform_texts(d, p, offer),
        "labels": compose.PLATFORM_LABELS,
    }
