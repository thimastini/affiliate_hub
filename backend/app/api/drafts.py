from datetime import datetime
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from app.config import Settings, get_settings
from app.connectors.base import Connector
from app.connectors.registry import get_connector
from app.auth import current_db
from app.llm.brief import SECTION_SCHEMAS
from app.llm.validate import normalize_hashtags
from app.llm.openrouter import OpenRouterClient
from app.services import bio, compose, media
from app.services.copywriter import REGENERATE_DEADLINE, CopyUnavailable, write_copy
from app.jobs.drafting import CHANNEL
from app.services.drafts import approve_draft
from app.services.links import CHANNEL_CODES, MANUAL, PAGE, LinkUnavailable, manual_link, page_card
from app.scheduler import run_job
from app.store import Db, catalog, drafts, posts
from app.store.records import Draft, Product
from app.timeutil import now_utc

router = APIRouter()
EDITABLE = ("pending", "approved", "failed")
PREVIEW_LINK = "https://s.shopee.com.br/…"


def get_llm_client(settings: Settings = Depends(get_settings)) -> OpenRouterClient | None:
    return OpenRouterClient(settings.openrouter_api_key) if settings.openrouter_api_key else None


def get_link_connector(settings: Settings = Depends(get_settings), db: Db = Depends(current_db)) -> Connector:
    return get_connector(settings, db)


def draft_dict(d: Draft, p: Product) -> dict:
    effective, _ = compose.price_and_date(d, p)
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
        "ai_cost": d.ai_cost or None,
        "image_url": d.image_url,
        # The store's photos of this product not yet copied into the draft, by position (what from-product takes).
        "product_photos": [{"index": i, "url": u} for i, u in enumerate(media.product_photos(d, p))
                           if not media.copied(d, i, u)],
        "media": [media.as_dict(d.id, m) for m in media.ordered(d)],
        "media_removed_at": d.media_removed_at,  # its files went 90 days after its newest post
        "status": d.status,
        "scheduled_for": d.scheduled_for,
        "approved_at": d.approved_at,
        # When a channel (the bot) actually published it; copies made by hand don't count.
        "published_at": d.last_published_at if d.status == "published" else None,
        "created_at": d.created_at,
    }


def one(db: Db, d: Draft) -> dict:
    product = catalog.get_product(db, d.product_id)
    if product is None:  # the list skips such drafts too
        raise HTTPException(404, "this draft's product is gone")
    return draft_dict(d, product)


def get_draft(db: Db, draft_id: str) -> Draft:
    d = drafts.get(db, draft_id)
    if d is None:
        raise HTTPException(404, "draft not found")
    return d


def editable_draft(db: Db, draft_id: str) -> Draft:
    d = get_draft(db, draft_id)
    if d.status not in EDITABLE:
        raise HTTPException(409, f"draft is {d.status}")
    return d


@router.get("/drafts/counts")
def draft_counts(db: Db = Depends(current_db)):
    """How many drafts each status tab holds."""
    return drafts.counts(db)


@router.get("/drafts")
def list_drafts(status: str | None = None, db: Db = Depends(current_db)):
    found = drafts.list_drafts(db, status)
    products = catalog.get_products(db, list({d.product_id for d in found}))
    return [draft_dict(d, products[d.product_id]) for d in found if d.product_id in products]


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
def patch_draft(draft_id: str, body: DraftPatch, db: Db = Depends(current_db)):
    d = editable_draft(db, draft_id)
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
    product = catalog.get_product(db, d.product_id)
    if body.content:
        _edit_content(d, product, body.content)
    drafts.update(db, d, "headline", "text", "scheduled_for", "price_override", "price_set_at", "link_override",
                  "content")
    if sent & {"headline", "price_override"}:
        bio.update_draft(db, d, product)  # name and price shown on the link-in-bio page
        bio.refresh(db)
    return draft_dict(d, product)


def _edit_content(d: Draft, product: Product, edits: dict[str, dict[str, str | list[str]]]) -> None:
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
    d.content = content
    if d.headline is None:  # a draft from before AI copy: its .text is still the raw product title
        d.headline, d.text = content["message"]["headline"], content["message"]["hook"]


class Regenerate(BaseModel):
    pool: Literal["free", "paid"]


@router.post("/drafts/{draft_id}/regenerate")
def regenerate(
    draft_id: str,
    body: Regenerate,
    db: Db = Depends(current_db),
    llm: OpenRouterClient | None = Depends(get_llm_client),
):
    d = editable_draft(db, draft_id)
    try:
        write_copy(db, d, llm, mode=body.pool, deadline_s=REGENERATE_DEADLINE)
    except CopyUnavailable as exc:  # the attempts are already logged
        name = "grátis" if body.pool == "free" else "pago"
        raise HTTPException(503, f"Nenhum modelo {name} respondeu ({exc}). O texto atual foi mantido.") from exc
    return one(db, d)


@router.post("/products/{product_id}/draft", status_code=201)
def draft_product(product_id: str, db: Db = Depends(current_db), llm: OpenRouterClient | None = Depends(get_llm_client)):
    """Draft one product now, outside the daily job (and its daily total)."""
    p = catalog.get_product(db, product_id)
    if p is None:
        raise HTTPException(404, "product not found")
    if p.excluded:
        raise HTTPException(409, "Produto excluído: volte a usá-lo antes de criar um rascunho.")
    if product_id in drafts.waiting_product_ids(db):
        raise HTTPException(409, "Este produto já tem um rascunho esperando.")
    d = drafts.save(db, Draft(id="", product_id=p.id, channel=CHANNEL, text=p.title, image_url=p.image_url,
                              created_at=now_utc()))
    write_copy(db, d, llm, deadline_s=REGENERATE_DEADLINE)  # no model in time: template copy, like the job
    return draft_dict(d, p)


class Approve(BaseModel):
    scheduled_for: datetime | None = None


@router.post("/drafts/{draft_id}/approve")
def approve(draft_id: str, body: Approve, db: Db = Depends(current_db)):
    editable_draft(db, draft_id)
    return one(db, approve_draft(db, draft_id, when=body.scheduled_for))


@router.post("/drafts/{draft_id}/publish-now")
def publish_now(draft_id: str, db: Db = Depends(current_db), settings: Settings = Depends(get_settings)):
    """A scheduled draft goes out now, through the publishing job (logged in Rotinas, never two at once).

    "sent" counts the channels it went out on: 0 means no channel was ready, though the draft still counts as published.
    """
    if get_draft(db, draft_id).status != "approved":
        raise HTTPException(409, "Só um rascunho agendado pode ser publicado agora.")
    count = lambda: sum(1 for p in posts.for_draft(db, draft_id) if p.channel != PAGE and p.external_post_id != MANUAL)
    before = count()
    run = run_job("publish_due", db.client, db.uid, settings, draft_id)
    if run.status == "skipped":
        raise HTTPException(409, "Uma publicação já está em andamento. Tente de novo em instantes.")
    return {"draft": one(db, get_draft(db, draft_id)), "status": run.status, "message": run.message,
            "sent": count() - before}


@router.post("/drafts/{draft_id}/reject")
def reject(draft_id: str, db: Db = Depends(current_db)):
    d = editable_draft(db, draft_id)
    d.status = "rejected"
    drafts.update(db, d, "status")
    return one(db, d)


class LinkRequest(BaseModel):
    channel: Literal[tuple(c for c in CHANNEL_CODES if c != PAGE)]  # type: ignore[valid-type]


@router.post("/drafts/{draft_id}/links")
def copy_link(draft_id: str, body: LinkRequest, db: Db = Depends(current_db),
              connector: Connector = Depends(get_link_connector)):
    """The link to paste when the owner copies a platform's text (see services/links.py)."""
    d = get_draft(db, draft_id)
    if d.status in ("rejected", "expired"):
        raise HTTPException(409, f"draft is {d.status}")
    try:
        post = manual_link(db, d, body.channel, connector, now_utc())
    except LinkUnavailable as exc:
        raise HTTPException(409, str(exc)) from exc
    except Exception as exc:  # the program's API failed: say so instead of a bare 500
        raise HTTPException(502, f"Não foi possível gerar o link: {exc}") from exc
    if bio.page_for(body.channel):
        bio.add_post(db, post, d)
    else:
        page_card(db, d, connector, now_utc())
    bio.refresh(db)  # the item shows up on the link-in-bio page right away
    return {"link": post.link, "sub_id": post.sub_id, "number": post.number}


@router.get("/drafts/{draft_id}/preview")
def preview(draft_id: str, db: Db = Depends(current_db)):
    d = get_draft(db, draft_id)
    p = catalog.get_product(db, d.product_id)
    return {"html": compose.telegram_html(d, p, d.link_override or PREVIEW_LINK)}


@router.get("/drafts/{draft_id}/texts")
def texts(draft_id: str, db: Db = Depends(current_db)):
    d = get_draft(db, draft_id)
    p = catalog.get_product(db, d.product_id)
    return {
        "telegram_html": compose.telegram_html(d, p, d.link_override or PREVIEW_LINK),
        "telegram_text": compose.telegram_text(d, p, d.link_override or compose.LINK_PLACEHOLDER),
        "link": d.link_override or compose.LINK_PLACEHOLDER,
        "link_placeholder": compose.LINK_PLACEHOLDER,
        **compose.platform_texts(d, p),
        "labels": compose.PLATFORM_LABELS,
    }
