"""Posts and commissions in Firestore."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.store import posts
from app.store.records import Conversion, Post

NOW = datetime(2026, 12, 2, 15, tzinfo=UTC)


def _post(db, channel="telegram", draft="d1", minutes=0, **kw):
    return posts.create(db, Post(number=0, draft_id=draft, channel=channel, published_at=NOW + timedelta(minutes=minutes), **kw))


def test_create_numbers_posts_and_reads_them_back(db):
    a, b = _post(db), _post(db)
    assert (a.number, b.number) == (1, 2)
    a.link = "https://x"
    posts.update(db, a)
    assert posts.get(db, 1).link == "https://x"
    posts.delete(db, 2)
    assert posts.get(db, 2) is None


def test_for_draft_recent_and_sub_ids(db):
    _post(db, "instagram", minutes=1, sub_id="ig-1")
    _post(db, "tiktok", minutes=2, sub_id="tt-2")
    _post(db, "instagram", draft="d2", minutes=3, sub_id="ig-3")
    assert [p.number for p in posts.for_draft(db, "d1", "instagram")] == [1]
    assert [p.number for p in posts.for_draft(db, "d1")] == [1, 2]
    assert [p.number for p in posts.recent(db, ["instagram", "tiktok"], 10)] == [3, 2, 1]
    assert [p.number for p in posts.recent(db, None, 2)] == [3, 2]
    assert sorted(posts.by_sub_ids(db, ["ig-1", "ig-3", "zz"])) == ["ig-1", "ig-3"]


def test_conversions_upsert_and_range(db):
    c = Conversion(id="", program="shopee", external_order_id="o1", sub_id="ig-1", order_value=Decimal("50"),
                   commission=Decimal("3.50"), status="pending", ordered_at=NOW)
    assert posts.save_conversion(db, c) is True
    c.status = "completed"
    assert posts.save_conversion(db, c) is False  # same order and sub-ID: updated, not new
    got = posts.conversions_between(db, NOW - timedelta(days=1), NOW + timedelta(days=1))
    assert [(x.status, x.commission) for x in got] == [("completed", Decimal("3.50"))]
    assert posts.conversions_between(db, NOW + timedelta(days=1), NOW + timedelta(days=2)) == []
