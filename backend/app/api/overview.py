from datetime import date, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_session
from app.services.earnings import earnings
from app.timeutil import now_utc, to_sp

router = APIRouter()


@router.get("/overview")
def overview(
    start: date | None = None,
    end: date | None = None,
    include_fixture: bool = False,
    session: Session = Depends(get_session),
):
    end = end or to_sp(now_utc()).date()
    start = start or end - timedelta(days=29)
    return {"start": start, "end": end, **earnings(session, start, end, include_fixture)}
