from datetime import UTC, datetime, time, timedelta
from decimal import Decimal

from app.store import Db, catalog, drafts
from app.store.records import Draft
from app.store.users import get_setting
from app.timeutil import SP, as_utc, now_utc, to_sp

PRICE_MAX_AGE = timedelta(hours=48)  # an approved draft never goes out with an older price
PENDING_MAX_AGE = timedelta(days=7)


def format_brl(value: Decimal) -> str:
    whole, cents = f"{value:,.2f}".split(".")
    return f"R$ {whole.replace(',', '.')},{cents}"


# 09, 12, 15, 18 and 21h: the researched peaks, one slot per default draft (docs/16-posting-times.md).
DEFAULT_WINDOW = {"start_hour": 9, "end_hour": 21, "interval_minutes": 180}


def posting_window(db: Db) -> dict:
    return {**DEFAULT_WINDOW, **get_setting(db, "posting_window")}


def next_free_slot(db: Db, channel: str, after: datetime) -> datetime:
    w = posting_window(db)
    taken = {as_utc(d.scheduled_for) for d in drafts.with_status(db, "approved")
             if d.channel == channel and d.scheduled_for}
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


def approve_draft(db: Db, draft_id: str, when: datetime | None = None, now: datetime | None = None) -> Draft:
    draft = drafts.get(db, draft_id)
    if draft is None:
        raise LookupError(f"draft {draft_id} not found")
    if draft.status not in ("pending", "approved", "failed"):
        raise ValueError(f"draft {draft_id} is {draft.status}")
    now = now or now_utc()
    draft.status = "approved"
    draft.approved_at = now
    draft.scheduled_for = when or next_free_slot(db, draft.channel, now)
    draft.retries = 0
    return drafts.update(db, draft, "status", "approved_at", "scheduled_for", "retries")


def expire_stale_drafts(db: Db, now: datetime) -> int:
    approved = drafts.with_status(db, "approved")
    products = catalog.get_products(db, list({d.product_id for d in approved}))
    stale = [d for d in approved
             if d.product_id not in products or products[d.product_id].seen_at < now - PRICE_MAX_AGE]
    stale += drafts.older_than(db, "pending", now - PENDING_MAX_AGE)
    for d in stale:
        d.status = "expired"
        drafts.update(db, d, "status")
    return len(stale)
