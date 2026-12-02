import logging
import threading
from datetime import datetime, timedelta
from collections.abc import Callable
from dataclasses import dataclass

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.connectors.base import Connector
from app.connectors.registry import get_connector
from app.jobs.conversions import import_conversions
from app.jobs.drafting import build_drafts
from app.jobs.ingest import ingest_offers, score_products
from app.services import bio, instagram, integrations, tiktok, youtube
from app.jobs.publishing import publish_due
from app.llm.openrouter import OpenRouterClient
from app.models import JobRun, Setting
from app.publishers.base import Publisher
from app.publishers.instagram import InstagramPublisher
from app.publishers.pinterest import PinterestPublisher
from app.publishers.telegram import TelegramPublisher
from app.publishers.tiktok import TikTokInboxPublisher
from app.publishers.youtube import YouTubePublisher
from app.timeutil import now_utc

log = logging.getLogger(__name__)
TZ = "America/Sao_Paulo"


@dataclass
class JobContext:
    connector: Connector
    publishers: dict[str, Publisher]
    llm: OpenRouterClient | None = None


@dataclass(frozen=True)
class JobSpec:
    name: str
    func: Callable[[Session, JobContext], object]
    default_cron: str


def _ingest(session: Session, ctx: JobContext):
    if not integrations.enabled(session, "shopee"):
        return "Shopee is switched off in Ajustes"
    try:
        count = ingest_offers(session, ctx.connector)
    except Exception:
        session.rollback()
        score_products(session)  # rows stored before the failure still get scored
        raise
    score_products(session)
    bio.refresh(session)  # fresh prices on the link-in-bio page
    return f"{count} offers ingested"


def _publish(session: Session, ctx: JobContext):
    try:
        count = publish_due(session, ctx.connector, ctx.publishers, now_utc())
    finally:
        bio.refresh(session)  # new posts say "link na bio": put them on the page (also after a partial failure)
    return f"{count} posts published"


JOBS: dict[str, JobSpec] = {
    spec.name: spec
    for spec in (
        JobSpec("ingest_offers", _ingest, "0 6 * * *"),
        JobSpec(
            "build_drafts",
            lambda s, ctx: f"{build_drafts(s, program=ctx.connector.program, llm=ctx.llm)} drafts created",
            "0 7 * * *",
        ),
        JobSpec(
            "publish_due",
            _publish,
            "*/5 * * * *",
        ),
        JobSpec(
            "import_conversions",
            lambda s, ctx: f"{import_conversions(s, ctx.connector, now_utc())} conversions imported"
            if integrations.enabled(s, "shopee") else "Shopee is switched off in Ajustes",
            "0 3 * * *",
        ),
    )
}


def make_context(settings: Settings, session: Session | None = None) -> JobContext:
    connector = get_connector(settings)
    # Sample data must never reach a real channel, whatever PUBLISH_ENABLED says.
    enabled = settings.publish_enabled and (connector.program != "fixture" or settings.allow_fixture_publish)
    publishers: dict[str, Publisher] = {}
    if integrations.enabled(session, "telegram"):
        publishers["telegram"] = TelegramPublisher(settings.telegram_bot_token, settings.telegram_channel_id, enabled)
    if settings.pinterest_access_token and settings.pinterest_board_id and integrations.enabled(session, "pinterest"):  # no board yet: skip, don't dry-run
        # Sandbox pins are private to the app owner, so sample data may go there.
        pin_enabled = settings.publish_enabled and (
            settings.pinterest_sandbox or connector.program != "fixture" or settings.allow_fixture_publish
        )
        publishers["pinterest"] = PinterestPublisher(
            settings.pinterest_access_token, settings.pinterest_board_id, pin_enabled, sandbox=settings.pinterest_sandbox
        )
    if session is not None:  # Instagram's, YouTube's and TikTok's logins live in the database
        ig_user = instagram.user_id(session)
        if (instagram.configured(settings) and ig_user and instagram.connection(session)["connected"]
                and integrations.enabled(session, "instagram")):
            # Instagram posts are public, so sample data stays out (the same guard as Telegram).
            publishers["instagram"] = InstagramPublisher(
                lambda: instagram.access_token(session), ig_user, enabled, lambda path: bio.public_photo(session, path))
        if youtube.configured(settings) and youtube.connection(session)["connected"] and integrations.enabled(session, "youtube"):
            # YouTube videos go out public, so sample data stays out too.
            publishers["youtube"] = YouTubePublisher(lambda: youtube.access_token(session, settings), enabled)
        tiktok_publisher = _tiktok(settings, session, connector)
        if tiktok_publisher:
            publishers["tiktok"] = tiktok_publisher
    return JobContext(
        llm=OpenRouterClient(settings.openrouter_api_key) if settings.openrouter_api_key else None,
        connector=connector,
        publishers=publishers,
    )


def _tiktok(settings: Settings, session: Session, connector: Connector) -> Publisher | None:
    mode = tiktok.mode(session)
    if mode in ("inbox", "direct") and settings.tiktok_client_key and tiktok.connection(session)["connected"]:
        # Inbox drafts and "Only me" posts are visible only to the owner, so sample data may go there.
        return TikTokInboxPublisher(
            lambda: tiktok.access_token(session, settings), settings.publish_enabled,
            lambda path: bio.public_photo(session, path), direct=mode == "direct",
        )
    return None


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
            result = JOBS[name].func(session, make_context(settings, session))
            run.status, run.message = "success", str(result) if result is not None else None
        except Exception as exc:
            session.rollback()
            log.exception("job %s failed", name)
            run.status, run.message = "failed", f"{type(exc).__name__}: {exc}"
        run.finished_at = now_utc()
        session.add(run)
        session.commit()
        return run


CRON_DAYS = ("sun", "mon", "tue", "wed", "thu", "fri", "sat")


def _cron_weekdays(field: str) -> str:
    """Standard cron numbers weekdays 0/7=Sunday; APScheduler uses 0=Monday. Translate to names."""
    days: set[int] = set()
    for part in field.split(","):
        rng, _, step = part.partition("/")
        if rng == "*":
            lo, hi = 0, 6
        elif "-" in rng and all(x.isdigit() for x in rng.split("-")):
            a, b = rng.split("-")
            lo, hi = int(a), int(b)
        elif rng.isdigit():
            lo = hi = int(rng)
        else:
            return field  # names (mon-fri) mean the same thing in both
        if not (0 <= lo <= hi <= 7):
            raise ValueError(f"invalid weekday field {field!r}")
        days.update(d % 7 for d in range(lo, hi + 1, int(step) if step else 1))
    if days == set(range(7)):
        return "*"
    return ",".join(CRON_DAYS[d] for d in sorted(days))


def parse_cron(expr: str) -> CronTrigger:
    fields = expr.split()
    if len(fields) != 5:
        raise ValueError(f"cron needs 5 fields (minute hour day month weekday), got {expr!r}")
    minute, hour, day, month, weekday = fields
    return CronTrigger(
        minute=minute, hour=hour, day=day, month=month, day_of_week=_cron_weekdays(weekday), timezone=TZ
    )


def _trigger(cron: str) -> CronTrigger:
    return parse_cron(cron)


def missed_jobs(session: Session, now: datetime) -> list[str]:
    """Daily-style jobs whose last tick (within 24h) passed without a successful run."""
    crons = saved_schedules(session)
    missed = []
    for name in JOBS:
        trigger = _trigger(crons[name])
        first = trigger.get_next_fire_time(None, now - timedelta(hours=24))
        if first is None:
            continue
        second = trigger.get_next_fire_time(first, first + timedelta(seconds=1))
        if second is not None and second - first < timedelta(hours=1):
            continue  # frequent jobs simply run on their next tick
        last_tick, tick = None, first
        while tick is not None and tick <= now:
            last_tick = tick
            tick = trigger.get_next_fire_time(tick, tick + timedelta(seconds=1))
        if last_tick is None:
            continue
        ran = session.scalar(
            select(JobRun.id).where(
                JobRun.job_name == name, JobRun.status == "success", JobRun.started_at >= last_tick
            )
        )
        if ran is None:
            missed.append(name)
    return missed


def mark_interrupted_runs(session: Session) -> int:
    result = session.execute(
        update(JobRun)
        .where(JobRun.status == "running")
        .values(status="failed", message="interrupted by a restart", finished_at=now_utc())
    )
    session.commit()
    return result.rowcount


def run_missed(names: list[str], session_factory: sessionmaker, settings: Settings) -> None:
    for name in names:  # JOBS order: ingest runs before drafting
        run_job(name, session_factory, settings)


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
