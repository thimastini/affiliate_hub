from datetime import date, timedelta

from fastapi import APIRouter, Depends

from app.auth import current_db
from app.services.earnings import earnings
from app.store import Db, catalog, drafts, posts
from app.timeutil import now_utc, to_sp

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
    return {"start": start, "end": end, **earnings(db, start, end, include_fixture)}


@router.get("/counts")
def counts(db: Db = Depends(current_db)):
    """The sidebar's numbers. Count queries cost a read per thousand documents, so this stays cheap to refresh."""
    midnight = to_sp(now_utc()).replace(hour=0, minute=0, second=0, microsecond=0)
    return {"drafts_pending": drafts.count(db, "pending"), "drafts_failed": drafts.count(db, "failed"),
            "products": catalog.count(db), "posts_today": posts.count_since(db, midnight)}
