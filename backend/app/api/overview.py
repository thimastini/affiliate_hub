from datetime import date, timedelta

from fastapi import APIRouter, Depends

from app.auth import current_db
from app.services.earnings import earnings
from app.store import Db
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
