import threading

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings, get_settings
from app.db import get_session, get_session_factory
from app.models import JobRun
from app.scheduler import JOBS, run_job, saved_schedules

router = APIRouter()


def run_dict(r: JobRun | None) -> dict | None:
    if r is None:
        return None
    return {
        "id": r.id,
        "job_name": r.job_name,
        "status": r.status,
        "message": r.message,
        "started_at": r.started_at,
        "finished_at": r.finished_at,
    }


def require_job(name: str) -> None:
    if name not in JOBS:
        raise HTTPException(404, f"unknown job {name!r}")


@router.get("/jobs")
def list_jobs(request: Request, session: Session = Depends(get_session)):
    scheduler = request.app.state.scheduler
    crons = saved_schedules(session)
    out = []
    for name in JOBS:
        job = scheduler.get_job(name) if scheduler else None
        last = session.scalar(select(JobRun).where(JobRun.job_name == name).order_by(JobRun.id.desc()))
        out.append(
            {
                "name": name,
                "cron": crons[name],
                "next_run": job.next_run_time if job else None,
                "last_run": run_dict(last),
            }
        )
    return out


@router.get("/jobs/{name}/runs")
def job_runs(name: str, limit: int = 20, session: Session = Depends(get_session)):
    require_job(name)
    rows = session.scalars(
        select(JobRun).where(JobRun.job_name == name).order_by(JobRun.id.desc()).limit(min(limit, 100))
    )
    return [run_dict(r) for r in rows]


def _thread(fn, *args) -> None:
    threading.Thread(target=fn, args=args, daemon=True).start()


@router.post("/jobs/{name}/run", status_code=202)
def run_now(
    name: str,
    request: Request,
    session_factory: sessionmaker = Depends(get_session_factory),
    settings: Settings = Depends(get_settings),
):
    require_job(name)
    runner = getattr(request.app.state, "run_in_background", _thread)
    runner(run_job, name, session_factory, settings)
    return {"started": name}
