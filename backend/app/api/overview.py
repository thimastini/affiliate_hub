from datetime import UTC, date, datetime, time, timedelta

from fastapi import APIRouter, Depends

from app.auth import current_db
from app.services import bio, demo
from app.services.earnings import earnings, total_between
from app.services.links import PAGE  # the link page's cards aren't posts of their own
from app.store import Db, catalog, drafts, posts
from app.timeutil import SP, now_utc, to_sp

router = APIRouter()


@router.get("/overview")
def overview(
    start: date | None = None,
    end: date | None = None,
    include_fixture: bool = False,
    db: Db = Depends(current_db),
):
    end = end or to_sp(now_utc()).date()
    start = start or end - timedelta(days=29)
    body = earnings(db, start, end, include_fixture)
    since, until = (datetime.combine(d, time(0), tzinfo=SP).astimezone(UTC) for d in (start, end + timedelta(days=1)))
    # The period before, cut where this one stands now: a half-over today isn't compared with a whole day.
    shift = timedelta(days=(end - start).days + 1)
    previous_total = total_between(db, since - shift, min(until, now_utc()) - shift, include_fixture)
    clicks = bio.clicks(db) if body["top_posts"] else {}  # it rereads the whole click log
    if clicks:  # only the link page's owner has any; then each post listed there shows a number, 0 included
        on_page = {ch for chs in bio.PAGE_CHANNELS.values() for ch in chs}
        for row in body["top_posts"]:
            if row["channel"] in on_page:
                row["clicks"] = clicks.get(row["post_id"], 0)
    published = posts.published_between(db, since, until)
    return {"start": start, "end": end, **body, "previous_total": previous_total,
            "posts": sum(1 for p in published if p.channel != PAGE and (include_fixture or not demo.demo_post(p)))}


@router.get("/counts")
def counts(db: Db = Depends(current_db)):
    """The sidebar's numbers. Count queries cost a read per thousand documents, so this stays cheap to refresh."""
    midnight = to_sp(now_utc()).replace(hour=0, minute=0, second=0, microsecond=0)
    return {"drafts_pending": drafts.count(db, "pending"), "drafts_failed": drafts.count(db, "failed"),
            "products": catalog.count(db), "posts_today": posts.count_since(db, midnight),
            "next_post_at": drafts.next_scheduled(db)}
