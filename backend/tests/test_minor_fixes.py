"""Regression tests for the review's deferred minor findings."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from app import scheduler
from app.config import get_settings
from app.connectors.base import Conversion
from app.connectors.fixture import FixtureConnector
from app.jobs.conversions import import_conversions
from app.jobs.drafting import build_drafts
from app.jobs.ingest import ingest_offers
from app.jobs.publishing import publish_due
from app.main import create_app
from app.scheduler import load_status, missed_jobs, parse_cron
from app.services.drafts import approve_draft, expire_stale_drafts
from app.store import catalog, categories, drafts, jobs, posts
from app.store.records import Category, JobRun
from app.store.users import update_user
from app.timeutil import SP


def sp(y, m, d, h, mi=0):
    return datetime(y, m, d, h, mi, tzinfo=SP).astimezone(UTC)


class Pub:
    channel, channel_code = "telegram", "tg"

    def publish(self, text, image_url, **kwargs):
        return "ok"


@pytest.fixture
def approved(person):
    """Three approved drafts, all overdue, with prices seen at 06:00."""
    update_user(person, {"drafts_per_day": 3})
    ingest_offers(person, FixtureConnector())
    build_drafts(person)
    for p in catalog.list_products(person, limit=100)[1]:
        p.seen_at = sp(2026, 12, 1, 6)
        catalog.save_product(person, p)
    made = drafts.list_drafts(person, None)
    for i, d in enumerate(made):
        approve_draft(person, d.id, when=sp(2026, 12, 1, 8) + timedelta(minutes=i))
    return made


# --- posting pace and window -------------------------------------------------

def test_overdue_drafts_keep_slot_spacing(person, approved):
    assert publish_due(person, FixtureConnector(), {"telegram": Pub()}, sp(2026, 12, 1, 10)) == 1
    # Still inside the default 3-hour interval, nothing goes out; once it has passed, the next one does.
    assert publish_due(person, FixtureConnector(), {"telegram": Pub()}, sp(2026, 12, 1, 10, 5)) == 0
    assert publish_due(person, FixtureConnector(), {"telegram": Pub()}, sp(2026, 12, 1, 12, 55)) == 0
    assert publish_due(person, FixtureConnector(), {"telegram": Pub()}, sp(2026, 12, 1, 13)) == 1


def test_nothing_published_outside_posting_window(person, approved):
    assert publish_due(person, FixtureConnector(), {"telegram": Pub()}, sp(2026, 12, 1, 23, 30)) == 0
    assert posts.recent(person, None, 10) == []


# --- expiry ---------------------------------------------------------------------

def test_approved_draft_expires_when_price_is_older_than_48h(person, approved):
    now = sp(2026, 12, 3, 7)  # offers seen 49h earlier
    assert expire_stale_drafts(person, now) == 3


def test_old_pending_draft_approved_today_is_not_expired(person, approved):
    d = drafts.get(person, approved[0].id)
    d.created_at = sp(2026, 11, 20, 8)  # drafted long ago, but its offer is fresh
    drafts.save(person, d)
    assert expire_stale_drafts(person, sp(2026, 12, 1, 12)) == 0


def test_pending_drafts_expire_after_7_days(person):
    update_user(person, {"drafts_per_day": 1})
    ingest_offers(person, FixtureConnector())
    build_drafts(person)
    d = drafts.list_drafts(person, None)[0]
    d.created_at = sp(2026, 11, 20, 8)
    drafts.save(person, d)
    assert expire_stale_drafts(person, sp(2026, 11, 28, 9)) == 1
    assert drafts.get(person, d.id).status == "expired"


# --- ingest keeps going past a failing keyword ----------------------------------

def test_ingest_skips_failing_keyword_and_continues(person):
    update_user(person, {"drafts_per_day": 30})  # keep every offer, so both keywords show
    categories.save(person, [Category(id="n1", keywords=["a", "b", "c"])])

    class Conn(FixtureConnector):
        def fetch_offers(self, keyword, page, **options):
            if keyword == "b":
                raise RuntimeError("rate limited (code 10030)")
            return super().fetch_offers(keyword, page, **options)

    # 8 searches: the category, Top Performing, and each word plain and seller-backed
    failed = []
    ingest_offers(person, Conn(), failed=failed)
    assert failed == ["b", "b (comissão extra)"]
    titles = {p.title.split(" ")[0] for p in catalog.list_products(person, limit=100)[1]}
    assert {"A", "C"} <= titles and "B" not in titles


# --- catch-up after downtime and interrupted runs -------------------------------

def test_missed_daily_jobs_are_detected(person):
    now = sp(2026, 12, 1, 9)
    scheduler.STATUS[(person.uid, "import_conversions")] = JobRun(
        id="", job_name="import_conversions", status="success", started_at=sp(2026, 12, 1, 3))
    missed = missed_jobs(person, now)
    assert "ingest_offers" in missed  # 06:00 tick never ran
    assert "build_drafts" in missed  # 07:00 tick never ran
    assert "import_conversions" not in missed
    assert "publish_due" not in missed  # frequent job, the next tick is minutes away


def test_a_run_killed_by_a_restart_is_caught_up(person):
    # Running runs aren't stored, so after a restart the stored status is the last finished run.
    jobs.record_status(person, JobRun(id="", job_name="ingest_offers", status="success",
                                      started_at=sp(2026, 11, 30, 6)))
    load_status(person.client, get_settings())  # the test person (u1@example.com) is allowed
    assert "ingest_offers" in missed_jobs(person, sp(2026, 12, 1, 6, 30))


# --- cron weekdays use standard numbering ----------------------------------------

@pytest.mark.parametrize(
    ("expr", "weekday"),
    [("0 9 * * 0", 6), ("0 9 * * 7", 6), ("0 9 * * 1", 0), ("0 9 * * 5", 4)],
)
def test_cron_weekday_numbers_follow_standard_cron(expr, weekday):
    trigger = parse_cron(expr)
    nxt = trigger.get_next_fire_time(None, datetime(2026, 12, 1, tzinfo=SP))
    assert nxt.weekday() == weekday


def test_cron_weekday_range():
    trigger = parse_cron("0 9 * * 1-5")
    start = datetime(2026, 12, 5, 10, tzinfo=SP)  # Saturday
    assert trigger.get_next_fire_time(None, start).weekday() == 0  # Monday


def test_invalid_cron_raises_value_error():
    with pytest.raises(ValueError):
        parse_cron("0 9 * *")


# --- SPA null byte and fixture commissions on posts ---------------------------------

def test_spa_null_byte_serves_index(tmp_path):
    (tmp_path / "index.html").write_text("<html>hub</html>")
    app = create_app(start_scheduler=False, static_dir=str(tmp_path))
    with TestClient(app) as c:
        r = c.get("/foo%00bar")
        assert r.status_code == 200 and r.text == "<html>hub</html>"


def test_posts_exclude_fixture_commission_by_default(client, db, approved):
    publish_due(db, FixtureConnector(), {"telegram": Pub()}, sp(2026, 12, 1, 10))
    [post] = posts.recent(db, ["telegram"], 10)

    class Sale(FixtureConnector):
        def fetch_conversions(self, since, until):
            return [Conversion("F1", post.sub_id, Decimal(50), Decimal("4.00"), "completed", sp(2026, 12, 1, 11))]

    import_conversions(db, Sale(), sp(2026, 12, 1, 12))
    row = lambda q: next(r for r in client.get(f"/api/posts{q}").json() if r["id"] == post.number)
    assert row("")["commission"] == 0
    assert row("?include_fixture=true")["commission"] == 4.0
