from datetime import UTC, datetime, timedelta

from app.config import Settings
from app.connectors.fixture import FixtureConnector
from app.connectors.registry import get_connector


def test_fixture_offers_deterministic():
    c = FixtureConnector()
    first, has_next = c.fetch_offers("organizador", 1)
    again, _ = c.fetch_offers("organizador", 1)
    assert len(first) == 5
    assert first == again
    assert has_next is True
    _, has_next_2 = c.fetch_offers("organizador", 2)
    assert has_next_2 is False


def test_fixture_link_contains_sub_ids():
    link = FixtureConnector().make_link("https://shopee.com.br/x", ["tg", "7"])
    assert "tg" in link and "7" in link


def test_fixture_conversions_use_given_sub_ids_in_range():
    c = FixtureConnector(sub_ids=["tg-1", "tg-2"])
    until = datetime(2026, 12, 1, tzinfo=UTC)
    since = until - timedelta(days=3)
    convs = c.fetch_conversions(since, until)
    assert convs
    assert {cv.sub_id for cv in convs} <= {"tg-1", "tg-2"}
    assert all(since <= cv.ordered_at <= until for cv in convs)


def test_registry_uses_fixture_without_keys():
    assert get_connector(Settings(shopee_app_id=None, shopee_app_secret=None)).program == "fixture"


def test_fixture_offers_have_categories_and_shop_type():
    offers, _ = FixtureConnector().fetch_offers("organizador", 1)
    for o in offers:
        assert len(o.category_ids) == 3
        assert str(o.category_ids[0]) in {"100636", "100630", "100631", "100632", "100637"}
        assert o.shop_type in {(), (1,), (2,)}
        assert 0 <= o.discount_rate <= 80


def test_fixture_lists_a_category_and_top_performing():
    c = FixtureConnector()
    by_cat, _ = c.fetch_offers(None, 1, category_id="100631", ams_only=True)
    assert by_cat and all(o.category_ids[0] == 100631 for o in by_cat)
    top, _ = c.fetch_offers(None, 1, top=True)
    assert top and top == c.fetch_offers(None, 1, top=True)[0]
