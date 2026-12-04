"""Regression tests for the final-review findings."""

import threading
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from app.config import Settings
from app.connectors.base import Offer
from app.connectors.fixture import FixtureConnector
from app.jobs.drafting import build_drafts
from app.jobs.ingest import ingest_offers
from app.jobs.publishing import publish_due
from app.scheduler import JOBS, JobSpec, make_context, run_job
from app.services import integrations, telegram
from app.services.drafts import approve_draft
from app.store.records import Category
from app.store import catalog, categories, drafts, posts
from app.store.users import put_setting, update_user

NOW = datetime(2026, 12, 1, 13, 0, tzinfo=UTC)


class FailingPublisher:
    channel, channel_code = "telegram", "tg"

    def __init__(self, fail_ids=()):
        self.fail_ids, self.sent = set(fail_ids), []

    def publish(self, text, image_url, **kwargs):
        if any(f"draft-{i}" in text for i in self.fail_ids):
            raise RuntimeError("Bad Request: wrong file identifier")
        self.sent.append(text)
        return "ok"


@pytest.fixture
def two_due(person):
    update_user(person, {"drafts_per_day": 2})
    ingest_offers(person, FixtureConnector())
    build_drafts(person)
    made = drafts.list_drafts(person, None)
    for i, d in enumerate(made):
        d.created_at = NOW - timedelta(hours=1)
        d.headline = f"draft-{d.id}"
        drafts.save(person, d)
        approve_draft(person, d.id, when=NOW - timedelta(minutes=30 - i))
    return [drafts.get(person, d.id) for d in made]


def test_failed_draft_does_not_block_the_queue(person, two_due):
    head, nxt = two_due
    pub = FailingPublisher(fail_ids={head.id})
    with pytest.raises(RuntimeError):
        publish_due(person, FixtureConnector(), {"telegram": pub}, NOW)
    assert drafts.get(person, head.id).status == "failed"
    assert posts.recent(person, None, 10) == []
    assert publish_due(person, FixtureConnector(), {"telegram": pub}, NOW) == 1
    assert drafts.get(person, nxt.id).status == "published"


def test_failed_draft_can_be_approved_again(person, two_due):
    head = two_due[0]
    head.status = "failed"
    drafts.save(person, head)
    assert approve_draft(person, head.id, now=NOW).status == "approved"


def test_job_does_not_run_twice_at_once(person, monkeypatch):
    started, release = threading.Event(), threading.Event()

    def slow(db, ctx):
        started.set()
        release.wait(5)
        return "done"

    monkeypatch.setitem(JOBS, "publish_due", JobSpec("publish_due", slow, "*/5 * * * *"))
    settings = Settings()
    t = threading.Thread(target=run_job, args=("publish_due", person.client, person.uid, settings))
    t.start()
    started.wait(5)
    second = run_job("publish_due", person.client, person.uid, settings)
    release.set()
    t.join(5)
    assert second.status == "skipped"


def own_channel(db):  # connected and switched on (new accounts start with it off)
    put_setting(db, telegram.KEY, {"chat_id": "123"})
    integrations.set_enabled(db, "telegram", True)


def test_fixture_mode_never_publishes_for_real(db, client):
    own_channel(db)
    integrations.set_live(db, True)
    settings = Settings(shopee_app_id=None, shopee_app_secret=None, telegram_bot_token="t")
    assert make_context(settings, db).publishers["telegram"].enabled is False


def test_fixture_publish_allowed_only_with_explicit_test_flag(db, client):
    own_channel(db)
    base = dict(shopee_app_id=None, shopee_app_secret=None, telegram_bot_token="t")
    integrations.set_live(db, True)
    assert make_context(Settings(**base, allow_fixture_publish=True), db).publishers["telegram"].enabled is True
    # The test flag alone never turns publishing on.
    integrations.set_live(db, False)
    assert make_context(Settings(**base, allow_fixture_publish=True), db).publishers["telegram"].enabled is False


def test_each_account_publishes_for_real_only_once_it_turns_that_on(db, client):
    own_channel(db)
    settings = Settings(telegram_bot_token="t", allow_fixture_publish=True)  # any connector
    assert make_context(settings, db).publishers["telegram"].enabled is False  # every account starts in test mode
    assert client.get("/api/settings").json()["connectors"]["publish_live"] is False
    assert client.put("/api/settings/publish-live", json={"value": True}).json() == {"publish_live": True}
    assert make_context(settings, db).publishers["telegram"].enabled is True
    assert client.get("/api/settings").json()["connectors"]["publish_live"] is True
    assert client.put("/api/settings/publish-live", json={"value": False}).json() == {"publish_live": False}
    assert make_context(settings, db).publishers["telegram"].enabled is False


def test_build_drafts_only_for_active_program(person):
    ingest_offers(person, FixtureConnector())
    assert build_drafts(person, program="shopee") == 0
    assert build_drafts(person, program="fixture") == 5


def test_ingest_failure_still_saves_and_scores_the_rest(person, monkeypatch):
    class HalfConnector(FixtureConnector):
        def fetch_offers(self, keyword, page, **options):
            if keyword == "b":
                raise RuntimeError("rate limit")
            return super().fetch_offers(keyword, page, **options)

    categories.save(person, [Category(id="n1", keywords=["a", "b"])])
    integrations.set_enabled(person, "shopee", True)  # new accounts start with it off
    monkeypatch.setattr("app.scheduler.get_connector", lambda s, db=None: HalfConnector())
    monkeypatch.setattr("app.jobs.ingest.RETRY_PAUSE", 0)
    run = run_job("ingest_offers", person.client, person.uid, Settings())
    assert run.status == "success" and "2 searches failed twice: b, b (comissão extra)" in run.message  # 2 of 6
    total, saved = catalog.list_products(person, limit=100)
    assert total > 0 and all(p.score is not None for p in saved)


def test_zero_or_missing_price_is_never_drafted(person):
    class ZeroPrice:
        program = "fixture"

        def fetch_offers(self, keyword, page, **options):
            o = Offer("z1", "Grátis?", "u", "i", Decimal("0"), 5.0, 9999, "L", Decimal("0.1"), Decimal(0))
            return ([o] if page == 1 else []), False

    ingest_offers(person, ZeroPrice())
    assert catalog.get_product(person, "fixture_z1") is None  # unpriced offers aren't kept
    assert build_drafts(person) == 0


def test_draft_text_length_capped(client, two_due):
    r = client.patch(f"/api/drafts/{two_due[0].id}", json={"text": "x" * 601})
    assert r.status_code == 422
