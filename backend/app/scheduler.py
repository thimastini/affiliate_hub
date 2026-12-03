import logging
import threading
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import cached_property

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from google.cloud import firestore

from app.auth import allowed
from app.config import Settings
from app.connectors.base import Connector
from app.connectors.fixture import FixtureConnector
from app.connectors.registry import get_connector, shares_keys
from app.connectors.shopee import ShopeeConnector
from app.joblog import capture
from app.jobs.conversions import import_conversions
from app.jobs.drafting import build_drafts
from app.jobs.ingest import ingest_offers
from app.jobs.publishing import publish_due, slot_open
from app.jobs.retention import cleanup
from app.llm.openrouter import OpenRouterClient
from app.publishers.base import Publisher
from app.publishers.facebook import FacebookPublisher
from app.publishers.instagram import InstagramPublisher
from app.publishers.pinterest import PinterestPublisher
from app.publishers.telegram import TelegramPublisher
from app.publishers.threads import ThreadsPublisher
from app.publishers.tiktok import TikTokInboxPublisher
from app.publishers.youtube import YouTubePublisher
from app.services import bio, integrations, meta, pinterest, telegram, threads, tiktok, youtube
from app.services import categories as category_list
from app.services.drafts import expire_stale_drafts
from app.store import Db, catalog, drafts, jobs
from app.store.records import JobRun
from app.store.users import all_uids, get_setting, user
from app.timeutil import now_utc

log = logging.getLogger(__name__)
TZ = "America/Sao_Paulo"


@dataclass
class JobContext:
    connector: Connector
    llm: OpenRouterClient | None = None
    make_publishers: Callable[[], dict[str, Publisher]] = field(default=dict, repr=False)

    @cached_property
    def publishers(self) -> dict[str, Publisher]:
        """Built on first use: reading every channel's login costs reads a run that posts nothing doesn't need."""
        return self.make_publishers()


@dataclass(frozen=True)
class JobSpec:
    name: str
    func: Callable[[Db, JobContext], object]
    default_cron: str


def _ingest(db: Db, ctx: JobContext):
    if not integrations.enabled(db, "shopee"):
        return "Shopee is switched off in Ajustes"
    started, failed = now_utc(), []
    try:
        count = ingest_offers(db, ctx.connector, failed=failed)
    finally:  # products saved before a failure still bring fresh prices to the link-in-bio page
        bio.refresh_prices(db, catalog.updated_since(db, started))
        bio.refresh(db)
    if failed:  # a few searches Shopee kept refusing don't fail the run: the rest was saved
        return f"{count} products saved; {len(failed)} searches failed twice: {', '.join(failed)}"
    return f"{count} products saved"


def _drafts(db: Db, ctx: JobContext):
    expire_stale_drafts(db, now_utc())  # once a day; publishing checks the one draft it sends
    return f"{build_drafts(db, program=ctx.connector.program, llm=ctx.llm)} drafts created"


def _publish(db: Db, ctx: JobContext):
    now = now_utc()
    if not drafts.due(db, now, limit=1) or not slot_open(db, now):
        return "0 posts published"  # the usual tick: one query; logins are read only when a post can go out
    try:
        count = publish_due(db, ctx.connector, ctx.publishers, now)
    finally:
        bio.refresh(db)  # new posts say "link na bio": put them on the page (also after a partial failure)
    return f"{count} posts published"


def _cleanup(db: Db, ctx: JobContext):
    threads.renew(db)  # daily, so a Threads login nobody posts with doesn't run out after 60 days
    return f"{cleanup(db, now_utc())} old records deleted"


JOBS: dict[str, JobSpec] = {
    spec.name: spec
    for spec in (
        JobSpec("ingest_offers", _ingest, "0 6 * * *"),
        JobSpec("build_drafts", _drafts, "0 7 * * *"),
        JobSpec("publish_due", _publish, "*/5 * * * *"),
        JobSpec(
            "import_conversions",
            lambda db, ctx: f"{import_conversions(db, ctx.connector, now_utc())} conversions imported"
            if integrations.enabled(db, "shopee") else "Shopee is switched off in Ajustes",
            "0 3 * * *",
        ),
        JobSpec("cleanup", _cleanup, "30 4 * * *"),
    )
}


def make_context(settings: Settings, db: Db | None = None) -> JobContext:
    connector = get_connector(settings, db)
    return JobContext(
        llm=OpenRouterClient(settings.openrouter_api_key) if settings.openrouter_api_key else None,
        connector=connector,
        make_publishers=lambda: _publishers(settings, db, connector),
    )


def _publishers(settings: Settings, db: Db | None, connector: Connector) -> dict[str, Publisher]:
    live = integrations.live(db)  # off until the person turns it on in Ajustes: posts are simulated
    # Sample data must never reach a real channel, whatever the switches say.
    enabled = live and (connector.program != "fixture" or settings.allow_fixture_publish)
    publishers: dict[str, Publisher] = {}
    # One shared hub bot posts to each person's own channel; the owner's .env channel is never someone else's.
    tg_channel = telegram.channel(db, settings)
    if (tg_channel or shares_keys(db)) and integrations.enabled(db, "telegram"):
        publishers["telegram"] = TelegramPublisher(settings.telegram_bot_token, tg_channel.get("chat_id"), enabled)
    if db is not None:  # Pinterest's, Meta's, YouTube's and TikTok's logins are stored per person
        board = pinterest.connection(db, settings)["board_id"] if pinterest.configured(settings) else None
        if board and integrations.enabled(db, "pinterest"):  # no board yet: skip, don't dry-run
            # Sandbox pins are private to their owner, so sample data may go there.
            pin_enabled = live and (
                settings.pinterest_sandbox or connector.program != "fixture" or settings.allow_fixture_publish
            )
            publishers["pinterest"] = PinterestPublisher(
                lambda: pinterest.access_token(db, settings), board, pin_enabled, sandbox=settings.pinterest_sandbox
            )
        # Instagram and Facebook share one Meta login. Their posts are public, so sample data stays out.
        if meta.configured(settings) and meta.ready(db, "instagram") and integrations.enabled(db, "instagram"):
            publishers["instagram"] = InstagramPublisher(
                lambda: meta.instagram_account(db)[1], meta.instagram_account(db)[0], enabled,
                lambda path: bio.public_photo(db, path))
        if meta.configured(settings) and meta.ready(db, "facebook") and integrations.enabled(db, "facebook"):
            publishers["facebook"] = FacebookPublisher(
                lambda: meta.facebook_page(db), enabled, lambda path: bio.public_photo(db, path))
        if threads.configured(settings) and threads.ready(db) and integrations.enabled(db, "threads"):
            publishers["threads"] = ThreadsPublisher(
                lambda: threads.account(db), enabled, lambda path: bio.public_photo(db, path))
        if youtube.configured(settings) and youtube.connection(db)["connected"] and integrations.enabled(db, "youtube"):
            # YouTube videos go out public, so sample data stays out too.
            publishers["youtube"] = YouTubePublisher(lambda: youtube.access_token(db, settings), enabled)
        tiktok_publisher = _tiktok(settings, db)
        if tiktok_publisher:
            publishers["tiktok"] = tiktok_publisher
    return publishers


def _tiktok(settings: Settings, db: Db) -> Publisher | None:
    mode = tiktok.mode(db)
    if mode in ("inbox", "direct") and settings.tiktok_client_key and tiktok.connection(db)["connected"]:
        # Inbox drafts and "Only me" posts are visible only to the owner, so sample data may go there.
        return TikTokInboxPublisher(
            lambda: tiktok.access_token(db, settings), integrations.live(db),
            lambda path: bio.public_photo(db, path), direct=mode == "direct",
        )
    return None


# Each person's last run of each job, kept in memory so the dashboard's polling reads no documents.
# Loaded from users/*/jobs/* at startup; every run also writes it back.
STATUS: dict[tuple[str, str], JobRun] = {}
CRONS: dict[tuple[str, str], str] = {}  # each person's schedules, as the scheduler uses them
# One run per job and person at a time: the scheduler and "run now" threads share these.
# One process runs the hub (one uvicorn worker, one container): these locks are what stops a double run.
_job_locks: dict[tuple[str, str], threading.Lock] = defaultdict(threading.Lock)


def _did_something(message: str | None) -> bool:
    head = (message or "").split(" ", 1)[0]
    return head.isdigit() and int(head) > 0


def _finish(db: Db, run: JobRun) -> None:
    STATUS[(db.uid, run.job_name)] = run
    jobs.record_status(db, run)
    if run.status == "failed" or _did_something(run.message):  # history keeps only runs worth reading
        jobs.add_history(db, run)


def run_job(name: str, client: firestore.Client, uid: str, settings: Settings) -> JobRun:
    """Run one person's job and record it. Never raises: failures are recorded instead."""
    lock = _job_locks[(uid, name)]
    if not lock.acquire(blocking=False):
        return JobRun(id="", job_name=name, status="skipped", message="already running", finished_at=now_utc())
    try:
        db = Db(client, uid)
        run = JobRun(id=db.col("jobRuns").document().id, job_name=name)  # its id now: the page follows its log live
        STATUS[(uid, name)] = run  # shows as running; not stored (a restart re-runs a missed daily job)
        try:
            with capture(run.log):
                result = JOBS[name].func(db, make_context(settings, db))
            run.status, run.message = "success", str(result) if result is not None else None
        except Exception as exc:
            log.exception("job %s failed for %s", name, uid)
            run.status, run.message = "failed", f"{type(exc).__name__}: {exc}"
        run.finished_at = now_utc()
        _finish(db, run)
        return run
    finally:
        lock.release()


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


def missed_jobs(db: Db, now: datetime) -> list[str]:
    """Daily-style jobs whose last tick (within 24h) passed without a successful run."""
    crons = saved_schedules(db)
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
        last = STATUS.get((db.uid, name))
        if last is None or last.status != "success" or last.started_at < last_tick:
            missed.append(name)
    return missed


def people(client: firestore.Client, settings: Settings) -> list[str]:
    """Everyone who signed in and is still on ALLOWED_EMAILS: taking an email off the list stops their jobs too."""
    return [uid for uid in all_uids(client) if allowed(user(Db(client, uid)).get("email"), settings)]


def load_status(client: firestore.Client, settings: Settings) -> list[str]:
    """Fill STATUS from each person's stored job status (one read per job per person). Returns the uids."""
    uids = people(client, settings)
    for uid in uids:
        for run in jobs.statuses(Db(client, uid)):
            STATUS[(uid, run.job_name)] = run
    return uids


def run_missed(names: list[str], client: firestore.Client, uid: str, settings: Settings) -> None:
    for name in names:  # JOBS order: ingest runs before drafting
        run_job(name, client, uid, settings)


def saved_schedules(db: Db) -> dict[str, str]:
    return {name: spec.default_cron for name, spec in JOBS.items()} | get_setting(db, "schedules")


def job_id(name: str, uid: str) -> str:
    return f"{name}:{uid}"


def sync_user_jobs(scheduler: BackgroundScheduler | None, client: firestore.Client, uid: str,
                   settings: Settings) -> None:
    """Add or update one person's jobs with their saved schedules (first sign-in, or a schedule change)."""
    crons = saved_schedules(Db(client, uid))
    for name in JOBS:
        CRONS[(uid, name)] = crons[name]
        if scheduler is None:
            continue
        if scheduler.get_job(job_id(name, uid)):
            scheduler.reschedule_job(job_id(name, uid), trigger=_trigger(crons[name]))
        else:
            scheduler.add_job(run_job, _trigger(crons[name]), id=job_id(name, uid),
                              args=[name, client, uid, settings], replace_existing=True)  # two tabs signing in


REFRESH_CATEGORIES_CRON = "0 5 * * 1"  # Mondays 05:00, before the daily search
NAMED_SUBCATEGORIES = 150  # fewer named subcategories than this: the list is still the seed (it names ~70; Shopee's ~250)


def refresh_categories_job(client: firestore.Client, settings: Settings) -> str:
    """The weekly refresh of Shopee's shared category list, with the keys of the first person who has them.

    The categories are the same for everyone and nothing of that person's is kept.
    """
    keyed = [c for c in (get_connector(settings, Db(client, uid)) for uid in people(client, settings))
             if isinstance(c, ShopeeConnector)]
    if not keyed:
        message = "no Shopee keys: the category list stays as it was"
        log.info("refresh_categories: %s", message)
        return message
    key = settings.openrouter_api_key
    for i, connector in enumerate(keyed):  # the first keys that work; a failed try writes nothing
        try:
            message = category_list.refresh(client, connector, category_list.translator(key) if key else None, now_utc())
        except Exception:
            if i == len(keyed) - 1:
                raise
            log.warning("refresh_categories: keys %d of %d failed, trying the next", i + 1, len(keyed), exc_info=True)
            continue
        log.info("refresh_categories: %s", message)
        return message
    raise AssertionError("unreachable")


def build_scheduler(client: firestore.Client, settings: Settings) -> BackgroundScheduler:
    scheduler = BackgroundScheduler(
        timezone=TZ,
        # After downtime each job runs once at most, never a burst of catch-up runs.
        job_defaults={"coalesce": True, "max_instances": 1, "misfire_grace_time": 3600},
    )
    for uid in people(client, settings):
        sync_user_jobs(scheduler, client, uid, settings)
    scheduler.add_job(refresh_categories_job, _trigger(REFRESH_CATEGORIES_CRON), args=[client, settings],
                      id="refresh_categories", replace_existing=True)
    named = sum(1 for c in category_list.categories.shared(client).values() if c.level == 2 and c.name_pt)
    if named < NAMED_SUBCATEGORIES:  # only the seed so far (first deploy, or the first refresh failed): fill it now
        scheduler.add_job(refresh_categories_job, args=[client, settings], id="refresh_categories_now",
                          next_run_time=now_utc(), replace_existing=True)
    return scheduler
