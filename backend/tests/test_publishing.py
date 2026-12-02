from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import httpx
import pytest
from sqlalchemy import func, select

from app.connectors.base import Conversion
from app.connectors.fixture import FixtureConnector
from app.jobs.conversions import import_conversions
from app.jobs.drafting import build_drafts
from app.jobs.ingest import ingest_offers, score_products
from app.jobs.publishing import publish_due
from app.models import Conversion as ConvRow, Draft, Post, Program, Setting
from app.publishers.telegram import TelegramPublisher
from app.services.drafts import approve_draft, next_free_slot
from app.services.earnings import earnings
from app.timeutil import SP

NOW = datetime(2026, 12, 1, 13, 0, tzinfo=UTC)  # 10:00 in São Paulo


def sp(y, m, d, h, mi=0):
    return datetime(y, m, d, h, mi, tzinfo=SP).astimezone(UTC)


class RecordingPublisher:
    channel, channel_code = "telegram", "tg"

    def __init__(self, fail=False):
        self.sent, self.fail = [], fail

    def publish(self, text, image_url):
        if self.fail:
            raise RuntimeError("telegram down")
        self.sent.append(text)
        return f"m{len(self.sent)}"


class LinkConnector(FixtureConnector):
    def __init__(self):
        super().__init__()
        self.link_calls = []

    def make_link(self, product_url, sub_ids):
        self.link_calls.append(sub_ids)
        return super().make_link(product_url, sub_ids)


@pytest.fixture
def drafts(session):
    ingest_offers(session, FixtureConnector())
    score_products(session)
    build_drafts(session, per_niche=3)
    for d in session.scalars(select(Draft)):
        d.created_at = NOW - timedelta(hours=1)
    session.commit()
    return session.scalars(select(Draft).order_by(Draft.id)).all()


def test_slot_skips_night(session):
    assert next_free_slot(session, "telegram", sp(2026, 12, 1, 22, 30)) == sp(2026, 12, 2, 8)


def test_slot_rounds_up_to_next_interval(session):
    assert next_free_slot(session, "telegram", sp(2026, 12, 1, 9, 15)) == sp(2026, 12, 1, 10)


def test_slot_skips_taken(session, drafts):
    approve_draft(session, drafts[0].id, when=sp(2026, 12, 1, 10))
    assert next_free_slot(session, "telegram", sp(2026, 12, 1, 9, 30)) == sp(2026, 12, 1, 11)


def test_slot_uses_posting_window_setting(session):
    session.add(Setting(key="posting_window", value={"start_hour": 9, "end_hour": 12, "interval_minutes": 30}))
    session.commit()
    assert next_free_slot(session, "telegram", sp(2026, 12, 1, 12, 10)) == sp(2026, 12, 2, 9)
    assert next_free_slot(session, "telegram", sp(2026, 12, 1, 9, 10)) == sp(2026, 12, 1, 9, 30)


def test_approve_assigns_next_slot(session, drafts):
    d = approve_draft(session, drafts[0].id, now=sp(2026, 12, 1, 9, 15))
    assert d.status == "approved"
    assert d.scheduled_for.replace(tzinfo=UTC) == sp(2026, 12, 1, 10)


def approve_all_due(session, drafts):
    for i, d in enumerate(drafts):
        approve_draft(session, d.id, when=NOW - timedelta(minutes=10 + i))


def test_publish_one_per_channel_per_run(session, drafts):
    approve_all_due(session, drafts)
    pub = RecordingPublisher()
    assert publish_due(session, FixtureConnector(), {"telegram": pub}, NOW) == 1
    statuses = sorted(d.status for d in session.scalars(select(Draft)))
    assert statuses == ["approved", "approved", "published"]


def test_publish_creates_post_with_sub_id(session, drafts):
    approve_all_due(session, drafts)
    conn = LinkConnector()
    publish_due(session, conn, {"telegram": RecordingPublisher()}, NOW)
    post = session.scalar(select(Post))
    assert post.sub_id == f"tg-{post.id}"
    assert conn.link_calls == [["tg", str(post.id)]]
    assert post.external_post_id == "m1"
    assert post.link and "tg" in post.link


def test_publish_skips_future_and_unapproved(session, drafts):
    approve_draft(session, drafts[0].id, when=NOW + timedelta(hours=1))
    assert publish_due(session, FixtureConnector(), {"telegram": RecordingPublisher()}, NOW) == 0


def test_publish_failure_marks_only_that_draft_failed(session, drafts):
    approve_all_due(session, drafts)
    with pytest.raises(RuntimeError):
        publish_due(session, FixtureConnector(), {"telegram": RecordingPublisher(fail=True)}, NOW)
    assert session.scalar(select(func.count(Post.id))) == 0
    assert sorted(d.status for d in session.scalars(select(Draft))) == ["approved", "approved", "failed"]


def test_publish_expires_stale_drafts_first(session, drafts):
    approve_all_due(session, drafts)
    from app.models import Offer

    for o in session.scalars(select(Offer)):
        o.seen_at = NOW - timedelta(hours=49)
    session.commit()
    assert publish_due(session, FixtureConnector(), {"telegram": RecordingPublisher()}, NOW) == 0
    assert {d.status for d in session.scalars(select(Draft))} == {"expired"}


def test_telegram_dry_run_makes_no_http_call():
    def handler(req):
        raise AssertionError("no HTTP in dry run")

    pub = TelegramPublisher("tok", "@ch", enabled=False, client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert pub.publish("hi", "https://img").startswith("dry-run-")


def test_telegram_sends_html_caption():
    seen = {}

    def handler(req):
        seen["url"] = str(req.url)
        seen["body"] = req.content.decode()
        return httpx.Response(200, json={"ok": True, "result": {"message_id": 42}})

    pub = TelegramPublisher("tok", "@ch", enabled=True, client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert pub.publish("<b>x</b>", "https://img") == "42"
    assert seen["url"].endswith("/bottok/sendPhoto")
    assert '"parse_mode":"HTML"' in seen["body"].replace(" ", "")


def test_telegram_error_raises():
    def handler(req):
        return httpx.Response(400, json={"ok": False, "description": "bad caption"})

    pub = TelegramPublisher("tok", "@ch", enabled=True, client=httpx.Client(transport=httpx.MockTransport(handler)))
    with pytest.raises(RuntimeError, match="bad caption"):
        pub.publish("x", None)


def add_conv(session, program, order, sub_id, commission, status="completed", when=NOW):
    pid = session.scalar(select(Program.id).where(Program.name == program))
    session.add(ConvRow(program_id=pid, external_order_id=order, sub_id=sub_id, order_value=Decimal("50"),
                        commission=Decimal(commission), status=status, ordered_at=when))
    session.commit()


def test_earnings_attributes_by_sub_id_and_counts_unattributed(session, drafts):
    approve_all_due(session, drafts)
    publish_due(session, FixtureConnector(), {"telegram": RecordingPublisher()}, NOW)
    post = session.scalar(select(Post))
    add_conv(session, "shopee", "A", post.sub_id, "3.00")
    add_conv(session, "shopee", "B", None, "1.50")
    add_conv(session, "shopee", "C", "tg-999", "1.00")  # unknown post
    add_conv(session, "shopee", "D", post.sub_id, "9.00", status="cancelled")
    e = earnings(session, date(2026, 11, 30), date(2026, 12, 1))
    assert e["total"] == Decimal("5.50")
    assert e["unattributed"] == Decimal("2.50")
    assert e["by_channel"] == [{"channel": "telegram", "commission": Decimal("3.00"), "orders": 1}]
    assert e["top_posts"][0]["post_id"] == post.id
    assert e["by_day"] == [{"day": "2026-12-01", "commission": Decimal("5.50")}]


def test_earnings_excludes_fixture_by_default(session):
    add_conv(session, "shopee", "A", None, "2.00")
    add_conv(session, "fixture", "F", None, "7.00")
    assert earnings(session, date(2026, 12, 1), date(2026, 12, 1))["total"] == Decimal("2.00")
    assert earnings(session, date(2026, 12, 1), date(2026, 12, 1), include_fixture=True)["total"] == Decimal("9.00")


class ConvConnector(FixtureConnector):
    def fetch_conversions(self, since, until):
        return [Conversion("O1", "tg-1", Decimal("30"), Decimal("1.5"), "pending", NOW)]


def test_import_conversions_upsert_idempotent(session):
    conn = ConvConnector()
    assert import_conversions(session, conn, NOW) == 1
    assert import_conversions(session, conn, NOW) == 1
    assert session.scalar(select(func.count(ConvRow.id))) == 1


@pytest.mark.parametrize(("run_at", "published"), [
    (sp(2026, 12, 1, 22, 0) + timedelta(milliseconds=6), 1),  # the real miss: the 22:00 run started at 22:00:00.006
    (sp(2026, 12, 1, 22, 5), 1),  # one run late (a restart)
    (sp(2026, 12, 1, 22, 16), 0),  # well past closing: waits for the morning
])
def test_last_slot_of_the_day_goes_out(session, drafts, run_at, published):
    for d in drafts[1:]:  # only one draft is due, so the per-run limit doesn't mask anything
        d.created_at = run_at - timedelta(hours=1)
    approve_draft(session, drafts[0].id, when=sp(2026, 12, 1, 22, 0))
    assert publish_due(session, FixtureConnector(), {"telegram": RecordingPublisher()}, run_at) == published
