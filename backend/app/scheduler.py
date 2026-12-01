import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.connectors.base import Connector
from app.connectors.registry import get_connector
from app.jobs.conversions import import_conversions
from app.jobs.drafting import build_drafts
from app.jobs.ingest import ingest_offers, score_products
from app.jobs.publishing import publish_due
from app.models import JobRun, Setting
from app.publishers.base import Publisher
from app.publishers.telegram import TelegramPublisher
from app.timeutil import now_utc

log = logging.getLogger(__name__)
TZ = "America/Sao_Paulo"


@dataclass
class JobContext:
    connector: Connector
    publishers: dict[str, Publisher]


@dataclass(frozen=True)
class JobSpec:
    name: str
    func: Callable[[Session, JobContext], object]
    default_cron: str


def _ingest(session: Session, ctx: JobContext):
    try:
        count = ingest_offers(session, ctx.connector)
    except Exception:
        session.rollback()
        score_products(session)  # rows stored before the failure still get scored
        raise
    score_products(session)
    return f"{count} offers ingested"


JOBS: dict[str, JobSpec] = {
    spec.name: spec
    for spec in (
        JobSpec("ingest_offers", _ingest, "0 6 * * *"),
        JobSpec(
            "build_drafts",
            lambda s, ctx: f"{build_drafts(s, program=ctx.connector.program)} drafts created",
            "0 7 * * *",
        ),
        JobSpec(
            "publish_due",
            lambda s, ctx: f"{publish_due(s, ctx.connector, ctx.publishers, now_utc())} posts published",
            "*/5 * * * *",
        ),
        JobSpec(
            "import_conversions",
            lambda s, ctx: f"{import_conversions(s, ctx.connector, now_utc())} conversions imported",
            "0 3 * * *",
        ),
    )
}


def make_context(settings: Settings) -> JobContext:
    connector = get_connector(settings)
    # Sample data must never reach a real channel, whatever PUBLISH_ENABLED says.
    enabled = settings.publish_enabled and connector.program != "fixture"
    return JobContext(
        connector=connector,
        publishers={
            "telegram": TelegramPublisher(settings.telegram_bot_token, settings.telegram_channel_id, enabled)
        },
    )


# One run per job at a time: the scheduler and "run now" threads share these.
_job_locks: dict[str, threading.Lock] = {name: threading.Lock() for name in JOBS}


def run_job(name: str, session_factory: sessionmaker, settings: Settings) -> JobRun:
    """Run a job, recording it in job_runs. Never raises: failures are recorded instead."""
    lock = _job_locks.setdefault(name, threading.Lock())
    if not lock.acquire(blocking=False):
        with session_factory() as session:
            run = JobRun(job_name=name, status="skipped", message="already running", finished_at=now_utc())
            session.add(run)
            session.commit()
            return run
    try:
        return _run_locked(name, session_factory, settings)
    finally:
        lock.release()


def _run_locked(name: str, session_factory: sessionmaker, settings: Settings) -> JobRun:
    with session_factory() as session:
        run = JobRun(job_name=name)
        session.add(run)
        session.commit()
        try:
            result = JOBS[name].func(session, make_context(settings))
            run.status, run.message = "success", str(result) if result is not None else None
        except Exception as exc:
            session.rollback()
            log.exception("job %s failed", name)
            run.status, run.message = "failed", f"{type(exc).__name__}: {exc}"
        run.finished_at = now_utc()
        session.add(run)
        session.commit()
        return run


def _trigger(cron: str) -> CronTrigger:
    return CronTrigger.from_crontab(cron, timezone=TZ)


def saved_schedules(session: Session) -> dict[str, str]:
    row = session.get(Setting, "schedules")
    return {name: spec.default_cron for name, spec in JOBS.items()} | (row.value if row else {})


def build_scheduler(session_factory: sessionmaker, settings: Settings) -> BackgroundScheduler:
    scheduler = BackgroundScheduler(
        timezone=TZ,
        # After downtime each job runs once at most, never a burst of catch-up runs.
        job_defaults={"coalesce": True, "max_instances": 1, "misfire_grace_time": 3600},
    )
    with session_factory() as session:
        crons = saved_schedules(session)
    for name in JOBS:
        scheduler.add_job(
            run_job, _trigger(crons[name]), id=name, args=[name, session_factory, settings]
        )
    return scheduler


def reschedule(scheduler: BackgroundScheduler, name: str, cron: str) -> None:
    try:
        trigger = _trigger(cron)
    except ValueError as exc:
        raise ValueError(f"invalid cron {cron!r}: {exc}") from exc
    scheduler.reschedule_job(name, trigger=trigger)
