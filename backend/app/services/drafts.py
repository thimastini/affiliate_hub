from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from html import escape

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import Draft, Setting
from app.timeutil import SP, as_utc, now_utc, to_sp

DISCLOSURE = (
    "📢 Publi · link de afiliado: posso ganhar comissão se você comprar. "
    "O preço é o mesmo pra você."
)
PRICE_MAX_AGE = timedelta(hours=48)  # an approved draft never goes out with an older price
PENDING_MAX_AGE = timedelta(days=7)


def format_brl(value: Decimal) -> str:
    whole, cents = f"{value:,.2f}".split(".")
    return f"R$ {whole.replace(',', '.')},{cents}"


def render_message(title: str, price: Decimal, seen_at: datetime, link: str) -> str:
    stamp = f"{format_brl(price)} (preço visto em {to_sp(seen_at):%d/%m})"
    return "\n".join(
        [DISCLOSURE, "", f"<b>{escape(title, quote=True)}</b>", stamp, escape(link, quote=True)]
    )


DEFAULT_WINDOW = {"start_hour": 8, "end_hour": 22, "interval_minutes": 60}


def posting_window(session: Session) -> dict:
    row = session.get(Setting, "posting_window")
    return {**DEFAULT_WINDOW, **(row.value if row else {})}


def next_free_slot(session: Session, channel: str, after: datetime) -> datetime:
    w = posting_window(session)
    taken = {
        as_utc(t)
        for t in session.scalars(
            select(Draft.scheduled_for).where(
                Draft.channel == channel, Draft.status == "approved", Draft.scheduled_for.is_not(None)
            )
        )
    }
    after = as_utc(after)
    day = to_sp(after).date()
    for _ in range(366):
        slot = datetime.combine(day, time(w["start_hour"]), tzinfo=SP)
        end = datetime.combine(day, time(w["end_hour"]), tzinfo=SP)
        while slot <= end:
            utc_slot = slot.astimezone(UTC)
            if utc_slot >= after and utc_slot not in taken:
                return utc_slot
            slot += timedelta(minutes=w["interval_minutes"])
        day += timedelta(days=1)
    raise RuntimeError("no free posting slot within a year")


def approve_draft(
    session: Session, draft_id: int, when: datetime | None = None, now: datetime | None = None
) -> Draft:
    draft = session.get(Draft, draft_id)
    if draft is None:
        raise LookupError(f"draft {draft_id} not found")
    if draft.status not in ("pending", "approved", "failed"):
        raise ValueError(f"draft {draft_id} is {draft.status}")
    now = now or now_utc()
    draft.status = "approved"
    draft.approved_at = now
    draft.scheduled_for = when or next_free_slot(session, draft.channel, now)
    session.commit()
    return draft


def expire_stale_drafts(session: Session, now: datetime) -> int:
    from app.jobs.ingest import latest_offer  # local import: ingest imports nothing from here

    expired = 0
    for d in session.scalars(select(Draft).where(Draft.status == "approved")).all():
        offer = latest_offer(session, d.product_id)
        if offer is None or offer.seen_at < now - PRICE_MAX_AGE:
            d.status = "expired"
            expired += 1
    result = session.execute(
        update(Draft)
        .where(Draft.status == "pending", Draft.created_at < now - PENDING_MAX_AGE)
        .values(status="expired")
    )
    session.commit()
    return expired + result.rowcount
