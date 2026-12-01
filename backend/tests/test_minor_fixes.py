"""Regression tests for the review's deferred minor findings."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.connectors.base import Offer
from app.connectors.fixture import FixtureConnector
from app.jobs.drafting import build_drafts
from app.jobs.ingest import ingest_offers, score_products
from app.jobs.publishing import publish_due
from app.main import create_app
from app.models import Draft, JobRun, Niche, Offer as OfferRow, Post, Product
from app.scheduler import mark_interrupted_runs, missed_jobs, parse_cron
from app.services.drafts import approve_draft, expire_stale_drafts
from app.timeutil import SP


def sp(y, m, d, h, mi=0):
    return datetime(y, m, d, h, mi, tzinfo=SP).astimezone(UTC)


class Pub:
    channel, channel_code = "telegram", "tg"

    def publish(self, text, image_url):
        return "ok"


@pytest.fixture
def approved(session):
    """Three approved drafts, all overdue, with fresh offers."""
    ingest_offers(session, FixtureConnector())
    score_products(session)
    build_drafts(session, per_niche=3)
    drafts = session.scalars(select(Draft).order_by(Draft.id)).all()
    for i, d in enumerate(drafts):
        approve_draft(session, d.id, when=sp(2026, 12, 1, 8) + timedelta(minutes=i))
    for o in session.scalars(select(OfferRow)):
        o.seen_at = sp(2026, 12, 1, 6)
    session.commit()
    return drafts


# --- posting pace and window -------------------------------------------------

def test_overdue_drafts_keep_slot_spacing(session, approved):
    assert publish_due(session, FixtureConnector(), {"telegram": Pub()}, sp(2026, 12, 1, 10)) == 1
    # 5 minutes later: still inside the 60-minute interval, nothing goes out.
    assert publish_due(session, FixtureConnector(), {"telegram": Pub()}, sp(2026, 12, 1, 10, 5)) == 0
    assert publish_due(session, FixtureConnector(), {"telegram": Pub()}, sp(2026, 12, 1, 11)) == 1


def test_nothing_published_outside_posting_window(session, approved):
    assert publish_due(session, FixtureConnector(), {"telegram": Pub()}, sp(2026, 12, 1, 23, 30)) == 0
    assert session.scalar(select(Post.id)) is None


# --- expiry ---------------------------------------------------------------------

def test_approved_draft_expires_when_price_is_older_than_48h(session, approved):
    now = sp(2026, 12, 3, 7)  # offers seen 49h earlier
    assert expire_stale_drafts(session, now) == 3


def test_old_pending_draft_approved_today_is_not_expired(session, approved):
    d = approved[0]
    d.created_at = sp(2026, 11, 20, 8)  # drafted long ago, but its offer is fresh
    session.commit()
    assert expire_stale_drafts(session, sp(2026, 12, 1, 12)) == 0


def test_pending_drafts_expire_after_7_days(session):
    ingest_offers(session, FixtureConnector())
    score_products(session)
    build_drafts(session, per_niche=1)
    d = session.scalar(select(Draft))
    d.created_at = sp(2026, 11, 20, 8)
    session.commit()
    assert expire_stale_drafts(session, sp(2026, 11, 28, 9)) == 1
    assert d.status == "expired"


# --- ingest keeps going past a failing keyword ----------------------------------

def test_ingest_skips_failing_keyword_and_continues(session):
    niche = session.scalar(select(Niche))
    niche.keywords = ["a", "b", "c"]
    session.commit()

    class Conn(FixtureConnector):
        def fetch_offers(self, keyword, page):
            if keyword == "b":
                raise RuntimeError("rate limited (code 10030)")
            return super().fetch_offers(keyword, page)

    with pytest.raises(RuntimeError, match="1 of 3 keywords failed: b"):
        ingest_offers(session, Conn())
    titles = {p.title.split(" ")[0] for p in session.scalars(select(Product))}
    assert titles == {"A", "C"}


# --- catch-up after downtime and interrupted runs -------------------------------

def test_missed_daily_jobs_are_detected(session):
    now = sp(2026, 12, 1, 9)
    session.add(JobRun(job_name="import_conversions", status="success", started_at=sp(2026, 12, 1, 3)))
    session.commit()
    missed = missed_jobs(session, now)
    assert "ingest_offers" in missed  # 06:00 tick never ran
    assert "build_drafts" in missed  # 07:00 tick never ran
    assert "import_conversions" not in missed
    assert "publish_due" not in missed  # frequent job, the next tick is minutes away


def test_running_rows_from_a_killed_process_are_closed(session):
    session.add(JobRun(job_name="ingest_offers", status="running"))
    session.commit()
    assert mark_interrupted_runs(session) == 1
    run = session.scalar(select(JobRun))
    assert run.status == "failed" and "interrupted" in run.message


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
    app = create_app(start_scheduler=False, migrate=False, static_dir=str(tmp_path))
    with TestClient(app) as c:
        r = c.get("/foo%00bar")
        assert r.status_code == 200 and r.text == "<html>hub</html>"


def test_posts_exclude_fixture_commission_by_default(client, session, approved):
    publish_due(session, FixtureConnector(), {"telegram": Pub()}, sp(2026, 12, 1, 10))
    post = session.scalar(select(Post))
    from app.models import Conversion, Program

    fixture_id = session.scalar(select(Program.id).where(Program.name == "fixture"))
    session.add(Conversion(program_id=fixture_id, external_order_id="F1", sub_id=post.sub_id,
                           order_value=Decimal(50), commission=Decimal("4.00"), status="completed",
                           ordered_at=sp(2026, 12, 1, 11)))
    session.commit()
    assert client.get("/api/posts").json()[0]["commission"] == 0
    assert client.get("/api/posts?include_fixture=true").json()[0]["commission"] == 4.0
