import threading

from fastapi import APIRouter, Depends, HTTPException, Request

from app.auth import current_db
from app.config import Settings, get_settings
from app.scheduler import CRONS, JOBS, STATUS, job_id, run_job
from app.store import Db, jobs
from app.store.records import JobRun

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
        "changes": r.changes,
    }


def require_job(name: str) -> None:
    if name not in JOBS:
        raise HTTPException(404, f"unknown job {name!r}")


@router.get("/jobs")
def list_jobs(request: Request, db: Db = Depends(current_db)):
    """From memory only: the dashboard polls this while a job runs."""
    scheduler = request.app.state.scheduler
    out = []
    for name, spec in JOBS.items():
        job = scheduler.get_job(job_id(name, db.uid)) if scheduler else None
        out.append({
            "name": name,
            "cron": CRONS.get((db.uid, name), spec.default_cron),
            "next_run": job.next_run_time if job else None,
            "last_run": run_dict(STATUS.get((db.uid, name))),
        })
    return out


@router.get("/jobs/{name}/runs")
def job_runs(name: str, limit: int = 20, db: Db = Depends(current_db)):
    """Runs that did something or failed (idle runs aren't kept)."""
    require_job(name)
    found = [run_dict(r) for r in jobs.history(db, name, min(limit, 100))]
    live = STATUS.get((db.uid, name))
    return [run_dict(live), *found] if live and live.status == "running" else found


@router.get("/jobs/{name}/runs/{run_id}/log")
def run_log(name: str, run_id: str, db: Db = Depends(current_db)):
    """One run's log: from memory while it runs (or if it was the last run), otherwise as it was saved."""
    require_job(name)
    if not run_id.isalnum():  # Firestore ids are letters and digits; anything else isn't a run
        raise HTTPException(404, "no such run")
    run = STATUS.get((db.uid, name))
    if run is None or run.id != run_id:
        run = jobs.get_run(db, run_id)  # the person's own runs only: the path is under their account
    if run is None or run.job_name != name:
        raise HTTPException(404, "no such run")
    return {"status": run.status, "message": run.message, "lines": run.log}


_runs: set[threading.Thread] = set()  # runs started with "Rodar agora", waited for on shutdown


def _thread(fn, *args) -> None:
    t = threading.Thread(target=fn, args=args, daemon=True)
    _runs.add(t)
    t.start()


def wait_for_runs(timeout: float) -> None:
    """On shutdown, let hand-started runs (e.g. a publish) finish, like the scheduler's own."""
    for t in list(_runs):
        t.join(timeout)
        _runs.discard(t)


@router.post("/jobs/{name}/run", status_code=202)
def run_now(name: str, request: Request, db: Db = Depends(current_db), settings: Settings = Depends(get_settings)):
    require_job(name)
    runner = getattr(request.app.state, "run_in_background", _thread)
    runner(run_job, name, db.client, db.uid, settings)
    return {"started": name}
