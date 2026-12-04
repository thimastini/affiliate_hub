from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import httpx
import pytest
from app.connectors.base import Conversion
from app.connectors.fixture import FixtureConnector
from app.jobs.conversions import import_conversions
from app.jobs.drafting import build_drafts
from app.jobs.ingest import ingest_offers
from app.jobs.publishing import publish_due
from app.publishers.base import Transient
from app.publishers.telegram import TelegramPublisher
from app.services.drafts import approve_draft, next_free_slot
from app.services.earnings import earnings, total_between
from app.store import catalog, categories, posts
from app.store import drafts as store
from app.store.records import Conversion as ConvRow
from app.store.users import put_setting, update_user
from app.timeutil import SP

NOW = datetime(2026, 12, 1, 13, 0, tzinfo=UTC)  # 10:00 in São Paulo


def sp(y, m, d, h, mi=0):
    return datetime(y, m, d, h, mi, tzinfo=SP).astimezone(UTC)


class RecordingPublisher:
    channel, channel_code = "telegram", "tg"

    def __init__(self, fail=False):
        self.sent, self.fail = [], fail

    def publish(self, text, image_url, **kwargs):
        if isinstance(self.fail, Exception):
            raise self.fail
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


HOURLY = {"start_hour": 8, "end_hour": 22, "interval_minutes": 60}


@pytest.fixture
def person(person):
    """Slot tests pin an hourly 08-22h window, so they test slot rules, not the default (test_drafts covers that)."""
    put_setting(person, "posting_window", HOURLY)
    return person


@pytest.fixture
def drafts(person):
    put_setting(person, "posting_window", HOURLY)  # also when another module (Pinterest, TikTok) uses this fixture
    update_user(person, {"drafts_per_day": 3})
    ingest_offers(person, FixtureConnector())
    build_drafts(person)
    out = []
    for d in sorted(store.list_drafts(person, None), key=lambda d: d.product_id):
        d.created_at = NOW - timedelta(hours=1)
        out.append(store.save(person, d))
    return out


def all_drafts(db):
    return store.list_drafts(db, None)


def all_posts(db):  # without the link page's own card (services/links.page_card)
    return [p for p in posts.recent(db, None, 100) if p.channel != "page"]


def test_slot_skips_night(person):
    assert next_free_slot(person, "telegram", sp(2026, 12, 1, 22, 30)) == sp(2026, 12, 2, 8)


def test_slot_rounds_up_to_next_interval(person):
    assert next_free_slot(person, "telegram", sp(2026, 12, 1, 9, 15)) == sp(2026, 12, 1, 10)


def test_slot_skips_taken(person, drafts):
    approve_draft(person, drafts[0].id, when=sp(2026, 12, 1, 10))
    assert next_free_slot(person, "telegram", sp(2026, 12, 1, 9, 30)) == sp(2026, 12, 1, 11)


def test_slot_uses_posting_window_setting(person):
    put_setting(person, "posting_window", {"start_hour": 9, "end_hour": 12, "interval_minutes": 30})
    assert next_free_slot(person, "telegram", sp(2026, 12, 1, 12, 10)) == sp(2026, 12, 2, 9)
    assert next_free_slot(person, "telegram", sp(2026, 12, 1, 9, 10)) == sp(2026, 12, 1, 9, 30)


def test_approve_assigns_next_slot(person, drafts):
    d = approve_draft(person, drafts[0].id, now=sp(2026, 12, 1, 9, 15))
    assert d.status == "approved"
    assert d.scheduled_for.replace(tzinfo=UTC) == sp(2026, 12, 1, 10)


def approve_all_due(person, drafts):
    for i, d in enumerate(drafts):
        approve_draft(person, d.id, when=NOW - timedelta(minutes=10 + i))


def test_publish_one_per_channel_per_run(person, drafts):
    approve_all_due(person, drafts)
    pub = RecordingPublisher()
    assert publish_due(person, FixtureConnector(), {"telegram": pub}, NOW) == 1
    statuses = sorted(d.status for d in all_drafts(person))
    assert statuses == ["approved", "approved", "published"]


def test_publish_creates_post_with_sub_id(person, drafts):
    approve_all_due(person, drafts)
    conn = LinkConnector()
    publish_due(person, conn, {"telegram": RecordingPublisher()}, NOW)
    [post] = all_posts(person)
    assert post.sub_id == f"tg-{post.number}"
    assert conn.link_calls == [["tg", str(post.number)], ["pg", str(post.number + 1)]]  # then the page card's own
    assert post.external_post_id == "m1"
    assert post.link and "tg" in post.link


def test_publish_skips_future_and_unapproved(person, drafts):
    approve_draft(person, drafts[0].id, when=NOW + timedelta(hours=1))
    assert publish_due(person, FixtureConnector(), {"telegram": RecordingPublisher()}, NOW) == 0


def test_publish_failure_marks_only_that_draft_failed(person, drafts):
    approve_all_due(person, drafts)
    with pytest.raises(RuntimeError):
        publish_due(person, FixtureConnector(), {"telegram": RecordingPublisher(fail=True)}, NOW)
    assert all_posts(person) == []
    assert sorted(d.status for d in all_drafts(person)) == ["approved", "approved", "failed"]


def due_draft(person, drafts):
    """One draft due now; the rest wait a month, so each run picks this one."""
    for d in drafts[1:]:
        approve_draft(person, d.id, when=NOW + timedelta(days=30))
    return approve_draft(person, drafts[0].id, when=NOW - timedelta(minutes=10))


def test_a_passing_failure_is_tried_again_later_then_gives_up(person, drafts):
    """Nothing was posted (a rate limit, a dropped connection): the draft keeps its turn a few more times."""
    first = due_draft(person, drafts)
    pub = RecordingPublisher(fail=Transient("telegram: rate limit"))
    run_at = NOW
    for waited in (15, 60, 240):
        with pytest.raises(RuntimeError, match="trying again"):
            publish_due(person, FixtureConnector(), {"telegram": pub}, run_at)
        d = store.get(person, first.id)
        assert d.status == "approved" and d.scheduled_for.replace(tzinfo=UTC) == run_at + timedelta(minutes=waited)
        run_at = d.scheduled_for.replace(tzinfo=UTC)
    with pytest.raises(RuntimeError) as raised:
        publish_due(person, FixtureConnector(), {"telegram": pub}, run_at)
    assert "trying again" not in str(raised.value)
    assert store.get(person, first.id).status == "failed" and all_posts(person) == []


def test_a_failure_that_may_have_posted_is_not_tried_again(person, drafts):
    first = due_draft(person, drafts)
    with pytest.raises(RuntimeError):
        publish_due(person, FixtureConnector(), {"telegram": RecordingPublisher(fail=httpx.ReadTimeout("slow"))}, NOW)
    assert store.get(person, first.id).status == "failed"


def test_a_connection_that_never_opened_or_a_link_that_failed_is_tried_again(person, drafts):
    first = due_draft(person, drafts)
    with pytest.raises(RuntimeError, match="trying again"):
        publish_due(person, FixtureConnector(), {"telegram": RecordingPublisher(fail=httpx.ConnectError("refused"))}, NOW)
    assert store.get(person, first.id).status == "approved"

    class NoLink(FixtureConnector):
        def make_link(self, product_url, sub_ids):
            raise RuntimeError("shopee: System Error (code 10000)")

    later = store.get(person, first.id).scheduled_for.replace(tzinfo=UTC)
    with pytest.raises(RuntimeError, match="trying again"):
        publish_due(person, NoLink(), {"telegram": RecordingPublisher()}, later)
    assert store.get(person, first.id).retries == 2


def test_approving_again_starts_the_retries_over(person, drafts):
    first = due_draft(person, drafts)
    with pytest.raises(RuntimeError):
        publish_due(person, FixtureConnector(), {"telegram": RecordingPublisher(fail=Transient("x"))}, NOW)
    assert approve_draft(person, first.id, when=NOW).retries == 0
    assert store.get(person, first.id).retries == 0


def test_publish_never_sends_a_price_older_than_48h(person, drafts):
    approve_all_due(person, drafts)
    for p in catalog.list_products(person, limit=100)[1]:
        p.seen_at = NOW - timedelta(hours=49)
        catalog.save_product(person, p)
    assert publish_due(person, FixtureConnector(), {"telegram": RecordingPublisher()}, NOW) == 0
    assert {d.status for d in all_drafts(person)} == {"expired"}


def test_posts_carry_what_the_link_page_needs(person, drafts):
    approve_all_due(person, drafts)
    publish_due(person, FixtureConnector(), {"telegram": RecordingPublisher()}, NOW)
    [post] = all_posts(person)
    draft = store.get(person, post.draft_id)
    product = catalog.get_product(person, draft.product_id)
    assert (post.title, post.product_id, post.program) == (product.title, product.id, "fixture")
    assert post.price == product.price and isinstance(post.price, Decimal)
    assert post.image_url == (draft.image_url or product.image_url) and post.category == categories.name(person.client, product.category_id)
    assert post.headline == draft.headline and draft.last_published_at == NOW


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


def test_telegram_waits_as_long_as_it_is_told_then_sends(tmp_path):
    """A 429 means Telegram didn't send it; parameters.retry_after says when to try again."""
    photo = tmp_path / "a.jpg"
    photo.write_bytes(b"PHOTO-BYTES")
    bodies, sleeps = [], []

    def handler(req):
        bodies.append(req.content)
        if len(bodies) == 1:
            return httpx.Response(429, json={"ok": False, "error_code": 429, "description": "Too Many Requests: retry after 3",
                                             "parameters": {"retry_after": 3}})
        return httpx.Response(200, json={"ok": True, "result": {"message_id": 7}})

    pub = TelegramPublisher("tok", "@ch", enabled=True, sleep=sleeps.append,
                            client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert pub.publish("x", None, files=[("image", photo, "image/jpeg")]) == "7"
    assert sleeps == [3] and all(b"PHOTO-BYTES" in b for b in bodies)  # the file is sent again in full


def test_telegram_long_waits_gateway_pages_and_upgraded_groups_fail_clearly():
    def pub(response):
        return TelegramPublisher("tok", "@ch", enabled=True, sleep=lambda s: 1 / 0,
                                 client=httpx.Client(transport=httpx.MockTransport(lambda r: response)))

    slow = httpx.Response(429, json={"ok": False, "description": "Too Many Requests: retry after 900",
                                     "parameters": {"retry_after": 900}})
    with pytest.raises(Transient, match="retry after 900"):  # Telegram didn't send it: the hub tries later
        pub(slow).publish("x", None)
    with pytest.raises(RuntimeError, match="HTTP 502"):
        pub(httpx.Response(502, text="<html>Bad Gateway</html>")).publish("x", None)
    upgraded = httpx.Response(400, json={"ok": False, "description": "Bad Request: group chat was upgraded to a supergroup chat",
                                         "parameters": {"migrate_to_chat_id": -1001234}})
    with pytest.raises(RuntimeError, match="connect it again"):
        pub(upgraded).publish("x", None)


def add_conv(person, program, order, sub_id, commission, status="completed", when=NOW, post=None):
    posts.save_conversion(person, ConvRow(
        id="", program=program, external_order_id=order, sub_id=sub_id, order_value=Decimal("50"),
        commission=Decimal(commission), status=status, ordered_at=when, channel=post.channel if post else None,
        product_id=post.product_id if post else None, product_title=post.title if post else None))


def test_earnings_attributes_by_sub_id_and_counts_unattributed(person, drafts):
    approve_all_due(person, drafts)
    publish_due(person, FixtureConnector(), {"telegram": RecordingPublisher()}, NOW)
    [post] = all_posts(person)
    add_conv(person, "shopee", "A", post.sub_id, "3.00", post=post)
    add_conv(person, "shopee", "B", None, "1.50")
    add_conv(person, "shopee", "C", "tg-999", "1.00")  # unknown post
    add_conv(person, "shopee", "D", post.sub_id, "9.00", status="cancelled", post=post)
    e = earnings(person, date(2026, 11, 30), date(2026, 12, 1))
    assert e["total"] == Decimal("5.50")
    assert e["unattributed"] == Decimal("2.50")
    assert e["by_channel"] == [{"channel": "telegram", "commission": Decimal("3.00"), "orders": 1}]
    assert e["top_posts"][0]["post_id"] == post.number
    assert e["top_products"][0] == {"product_id": post.product_id, "commission": Decimal("3.00"), "orders": 1,
                                    "title": post.title}
    assert e["by_day"] == [{"day": "2026-12-01", "commission": Decimal("5.50")}]


def test_earnings_read_no_posts(person, monkeypatch):
    add_conv(person, "shopee", "A", "tg-1", "2.00")
    for name in ("get", "recent", "by_sub_ids", "for_draft", "conversions_for"):
        monkeypatch.setattr(posts, name, lambda *a, **k: (_ for _ in ()).throw(AssertionError("read a post")))
    assert earnings(person, date(2026, 12, 1), date(2026, 12, 1))["total"] == Decimal("2.00")


def test_earnings_excludes_fixture_by_default(person):
    add_conv(person, "shopee", "A", None, "2.00")
    add_conv(person, "fixture", "F", None, "7.00")
    assert earnings(person, date(2026, 12, 1), date(2026, 12, 1))["total"] == Decimal("2.00")
    assert earnings(person, date(2026, 12, 1), date(2026, 12, 1), include_fixture=True)["total"] == Decimal("9.00")


def test_earnings_splits_confirmed_and_pending(person):
    add_conv(person, "shopee", "A", None, "3.00", status="completed")
    add_conv(person, "shopee", "B", None, "1.50", status="pending")
    add_conv(person, "shopee", "C", None, "0.50", status="unpaid")
    add_conv(person, "shopee", "D", None, "9.00", status="cancelled")
    e = earnings(person, date(2026, 12, 1), date(2026, 12, 1))
    assert e["confirmed"] == Decimal("3.00")
    assert e["pending"] == Decimal("2.00")
    assert e["confirmed"] + e["pending"] == e["total"]


def test_total_between_matches_the_earnings_total(person):
    add_conv(person, "shopee", "A", None, "3.00")
    add_conv(person, "shopee", "B", None, "1.50", status="pending")
    add_conv(person, "shopee", "C", None, "9.00", status="cancelled")
    add_conv(person, "fixture", "F", None, "7.00")
    since, until = NOW - timedelta(days=1), NOW + timedelta(days=1)
    assert total_between(person, since, until) == Decimal("4.50")
    assert total_between(person, since, until, include_fixture=True) == Decimal("11.50")
    assert earnings(person, date(2026, 12, 1), date(2026, 12, 1))["total"] == Decimal("4.50")


class ConvConnector(FixtureConnector):
    def fetch_conversions(self, since, until):
        return [Conversion("O1", "tg-1", Decimal("30"), Decimal("1.5"), "pending", NOW)]


def test_import_conversions_upsert_idempotent(person):
    conn = ConvConnector()
    assert import_conversions(person, conn, NOW) == 1
    assert import_conversions(person, conn, NOW) == 1
    assert len(posts.conversions_between(person, NOW - timedelta(days=1), NOW + timedelta(days=1))) == 1


def test_import_rereads_the_three_months_shopee_keeps(person):
    """Orders settle over weeks; one bought 35 days ago and completed on day 40 must still be re-read."""
    seen = []

    class Window(ConvConnector):
        def fetch_conversions(self, since, until):
            seen.append((since, until))
            return []

    import_conversions(person, Window(), NOW)
    assert seen == [(NOW - timedelta(days=89), NOW)]  # Shopee keeps "3 months": at least 90 days


def test_import_copies_the_post_onto_the_order_and_totals_the_post(person, drafts):
    approve_all_due(person, drafts)
    publish_due(person, FixtureConnector(), {"telegram": RecordingPublisher()}, NOW)
    [post] = all_posts(person)

    class Two(FixtureConnector):
        def fetch_conversions(self, since, until):
            return [Conversion("O1", post.sub_id, Decimal("30"), Decimal("1.5"), "pending", NOW),
                    Conversion("O2", post.sub_id, Decimal("30"), Decimal("9"), "cancelled", NOW)]

    import_conversions(person, Two(), NOW)
    conv = posts.conversions_between(person, NOW - timedelta(days=1), NOW + timedelta(days=1))[0]
    assert (conv.channel, conv.product_id, conv.product_title) == ("telegram", post.product_id, post.title)
    assert posts.get(person, post.number).commission == Decimal("1.5")  # cancelled orders don't count


@pytest.mark.parametrize(("run_at", "published"), [
    (sp(2026, 12, 1, 22, 0) + timedelta(milliseconds=6), 1),  # the real miss: the 22:00 run started at 22:00:00.006
    (sp(2026, 12, 1, 22, 5), 1),  # one run late (a restart)
    (sp(2026, 12, 1, 22, 16), 0),  # well past closing: waits for the morning
])
def test_last_slot_of_the_day_goes_out(person, drafts, run_at, published):
    approve_draft(person, drafts[0].id, when=sp(2026, 12, 1, 22, 0))
    assert publish_due(person, FixtureConnector(), {"telegram": RecordingPublisher()}, run_at) == published


def test_publishing_drops_the_music_working_files_but_keeps_the_video(person, drafts, tmp_path, monkeypatch):
    """Once out, the music can't change: only the published video stays (services/soundtrack.py)."""
    from app.config import get_settings
    from app.services import media, soundtrack

    monkeypatch.setattr(get_settings(), "media_dir", str(tmp_path / "media"))
    approve_all_due(person, drafts)
    folders = [media.media_root(person.uid) / d.id for d in drafts]
    for folder in folders:
        folder.mkdir(parents=True)
        for name in (soundtrack.VIDEO, soundtrack.MUSIC, "soundtrack-preview-7.mp4", "a" * 32 + ".mp4"):
            (folder / name).write_bytes(b"x")
    publish_due(person, FixtureConnector(), {"telegram": RecordingPublisher()}, NOW)
    [published] = [d for d in all_drafts(person) if d.status == "published"]
    left = {f.name: sorted(p.name for p in f.iterdir()) for f in folders}
    assert left[published.id] == ["a" * 32 + ".mp4"]
    assert all(len(names) == 4 for d, names in left.items() if d != published.id)  # the others still can change


def test_publishing_one_draft_now_skips_its_time_and_the_window(person, drafts):
    approve_draft(person, drafts[1].id, when=NOW + timedelta(hours=5))
    approve_draft(person, drafts[0].id, when=NOW - timedelta(minutes=5))  # another one, already due
    night = sp(2026, 12, 1, 23, 30)  # after the 08-22h window
    tg = RecordingPublisher()
    assert publish_due(person, FixtureConnector(), {"telegram": tg}, night, draft_id=drafts[1].id) == 1
    assert store.get(person, drafts[1].id).status == "published"
    assert store.get(person, drafts[0].id).status == "approved"  # only the chosen one went out


def test_publishing_now_leaves_the_schedule_alone(person, drafts):
    from app.jobs.publishing import slot_open
    from app.store.users import user

    approve_draft(person, drafts[1].id, when=NOW + timedelta(hours=5))
    before = user(person).get("last_auto_post_at")
    assert publish_due(person, FixtureConnector(), {"telegram": RecordingPublisher()}, NOW, draft_id=drafts[1].id) == 1
    assert user(person).get("last_auto_post_at") == before and slot_open(person, NOW)  # the next slot isn't pushed back


def test_publishing_now_takes_only_scheduled_drafts(person, drafts):
    assert publish_due(person, FixtureConnector(), {"telegram": RecordingPublisher()}, NOW, draft_id=drafts[0].id) == 0
    assert store.get(person, drafts[0].id).status == "pending"


def test_with_no_channel_ready_a_due_draft_stays_scheduled(person, drafts):
    approve_draft(person, drafts[0].id, when=NOW - timedelta(minutes=5))
    assert publish_due(person, FixtureConnector(), {}, NOW) == 0
    assert publish_due(person, FixtureConnector(), {}, NOW, draft_id=drafts[0].id) == 0  # "Publicar agora" too
    assert store.get(person, drafts[0].id).status == "approved" and all_posts(person) == []


def test_a_draft_no_ready_channel_can_post_fails_instead_of_counting_as_published(person, drafts):
    from app.publishers.base import SkipChannel

    class Skips:
        channel_code = "vid"

        def publish(self, text, image_url, **kwargs):
            raise SkipChannel("needs a video")

    approve_draft(person, drafts[0].id, when=NOW - timedelta(minutes=5))
    with pytest.raises(RuntimeError, match="no channel could post it"):
        publish_due(person, FixtureConnector(), {"tiktok": Skips()}, NOW)
    assert store.get(person, drafts[0].id).status == "failed"  # out of the queue, and says it didn't go out

