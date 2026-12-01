"""Regression tests for the final-review findings."""

import threading
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.config import Settings
from app.connectors.base import Offer
from app.connectors.fixture import FixtureConnector
from app.jobs.drafting import build_drafts
from app.jobs.ingest import ingest_offers, score_products
from app.jobs.publishing import publish_due
from app.models import Draft, Niche, Post, Product, Program
from app.scheduler import JOBS, JobSpec, make_context, run_job
from app.services.drafts import approve_draft

NOW = datetime(2026, 12, 1, 13, 0, tzinfo=UTC)


class FailingPublisher:
    channel, channel_code = "telegram", "tg"

    def __init__(self, fail_ids=()):
        self.fail_ids, self.sent = set(fail_ids), []

    def publish(self, text, image_url):
        if any(f"draft-{i}" in text for i in self.fail_ids):
            raise RuntimeError("Bad Request: wrong file identifier")
        self.sent.append(text)
        return "ok"


@pytest.fixture
def two_due(session):
    ingest_offers(session, FixtureConnector())
    score_products(session)
    build_drafts(session, per_niche=2)
    drafts = session.scalars(select(Draft).order_by(Draft.id)).all()
    for i, d in enumerate(drafts):
        d.created_at = NOW - timedelta(hours=1)
        d.text = f"draft-{d.id}"
        session.commit()
        approve_draft(session, d.id, when=NOW - timedelta(minutes=30 - i))
    return drafts


def test_failed_draft_does_not_block_the_queue(session, two_due):
    head, nxt = two_due
    pub = FailingPublisher(fail_ids={head.id})
    with pytest.raises(RuntimeError):
        publish_due(session, FixtureConnector(), {"telegram": pub}, NOW)
    session.expire_all()
    assert session.get(Draft, head.id).status == "failed"
    assert session.scalar(select(func.count(Post.id))) == 0
    assert publish_due(session, FixtureConnector(), {"telegram": pub}, NOW) == 1
    assert session.get(Draft, nxt.id).status == "published"


def test_failed_draft_can_be_approved_again(session, two_due):
    head = two_due[0]
    head.status = "failed"
    session.commit()
    assert approve_draft(session, head.id, now=NOW).status == "approved"


def test_job_does_not_run_twice_at_once(session_factory, session, monkeypatch):
    started, release = threading.Event(), threading.Event()

    def slow(session, ctx):
        started.set()
        release.wait(5)
        return "done"

    monkeypatch.setitem(JOBS, "publish_due", JobSpec("publish_due", slow, "*/5 * * * *"))
    settings = Settings()
    t = threading.Thread(target=run_job, args=("publish_due", session_factory, settings))
    t.start()
    started.wait(5)
    second = run_job("publish_due", session_factory, settings)
    release.set()
    t.join(5)
    assert second.status == "skipped"


def test_fixture_mode_never_publishes_for_real():
    settings = Settings(
        shopee_app_id=None, shopee_app_secret=None,
        telegram_bot_token="t", telegram_channel_id="@c", publish_enabled=True,
    )
    assert make_context(settings).publishers["telegram"].enabled is False


def test_fixture_publish_allowed_only_with_explicit_test_flag():
    base = dict(shopee_app_id=None, shopee_app_secret=None, telegram_bot_token="t",
                telegram_channel_id="123", publish_enabled=True)
    assert make_context(Settings(**base, allow_fixture_publish=True)).publishers["telegram"].enabled is True
    # The test flag alone never turns publishing on.
    off = {**base, "publish_enabled": False}
    assert make_context(Settings(**off, allow_fixture_publish=True)).publishers["telegram"].enabled is False


def test_build_drafts_only_for_active_program(session):
    ingest_offers(session, FixtureConnector())
    score_products(session)
    assert build_drafts(session, per_niche=5, program="shopee") == 0
    assert build_drafts(session, per_niche=5, program="fixture") == 5


def test_ingest_failure_still_scores_stored_rows(session_factory, session, monkeypatch):
    class HalfConnector(FixtureConnector):
        def fetch_offers(self, keyword, page):
            if keyword == "b":
                raise RuntimeError("rate limit")
            return super().fetch_offers(keyword, page)

    niche = session.scalar(select(Niche))
    niche.keywords = ["a", "b"]
    session.commit()
    monkeypatch.setattr("app.scheduler.get_connector", lambda s: HalfConnector())
    run = run_job("ingest_offers", session_factory, Settings())
    assert run.status == "failed"
    with session_factory() as s:
        assert s.scalar(select(func.count(Product.id))) > 0
        assert s.scalar(select(func.count(Product.id)).where(Product.score.is_(None))) == 0


def test_zero_or_missing_price_is_never_drafted(session):
    program = session.scalar(select(Program).where(Program.name == "fixture"))

    class ZeroPrice:
        program = "fixture"

        def fetch_offers(self, keyword, page):
            o = Offer("z1", "Grátis?", "u", "i", Decimal("0"), 5.0, 9999, "L", Decimal("0.1"), Decimal(0))
            return ([o] if page == 1 else []), False

    ingest_offers(session, ZeroPrice())
    score_products(session)
    assert session.scalar(select(Product.score).where(Product.program_id == program.id)) is None
    assert build_drafts(session, per_niche=5) == 0


def test_sqlite_engine_uses_wal_and_busy_timeout(tmp_path):
    from app.db import make_engine

    eng = make_engine(f"sqlite:///{tmp_path}/x.db")
    with eng.connect() as c:
        assert c.exec_driver_sql("PRAGMA journal_mode").scalar() == "wal"
        assert c.exec_driver_sql("PRAGMA busy_timeout").scalar() >= 30000


def test_draft_text_length_capped(client, two_due):
    r = client.patch(f"/api/drafts/{two_due[0].id}", json={"text": "x" * 601})
    assert r.status_code == 422
