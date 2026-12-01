from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import get_session

router = APIRouter()


@router.get("/health")
def health(request: Request, session: Session = Depends(get_session)):
    try:
        session.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    scheduler = getattr(request.app.state, "scheduler", None)
    return {
        "status": "ok" if db_ok else "error",
        "db": db_ok,
        "scheduler": bool(scheduler and scheduler.running),
    }
