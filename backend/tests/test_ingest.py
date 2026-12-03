"""Quality-first product search: score everything Shopee returns, keep only the best."""

from decimal import Decimal

import pytest

from app.connectors.base import Offer
from app.jobs import ingest
from app.jobs.ingest import ingest_offers
from app.store import catalog
from app.store import categories
from app.store.records import Category
from app.store.users import ensure_user, update_user


def offer(ext, price="49.90", sales=100, rating=4.8, commission="0.05", extra="0"):
    return Offer(ext, f"P{ext}", f"https://shopee.com.br/{ext}", "img", Decimal(price), rating, sales,
                 "Loja", Decimal(commission), Decimal(extra))


def test_the_sellers_extra_is_already_inside_the_commission_rate():
    """Shopee's commissionRate is the total: 0.13 = 0.03 Shopee + 0.10 seller. Adding the extra again counted it twice."""
    assert ingest.offer_score(offer("a", commission="0.13", extra="0.10")) == ingest.offer_score(offer("b", commission="0.13"))


class StubConnector:
    program = "fixture"

    def __init__(self, by_keyword, fail_on=None):
        self.by_keyword = by_keyword
        self.fail_on = fail_on

    def fetch_offers(self, keyword, page):
        if keyword == self.fail_on:
            raise RuntimeError("boom")
        return (self.by_keyword.get(keyword, []) if page == 1 else []), False


@pytest.fixture
def person(db):
    ensure_user(db.client, db.uid, "u1@example.com", "Test")
    categories.save(db, [Category(id="n1", keywords=["a"])])
    return db


def set_category(db, keywords, enabled=True):
    categories.save(db, [Category(id="n1", keywords=keywords, enabled=enabled)])


def saved(db):
    return {p.external_id: p for p in catalog.list_products(db, limit=200)[1]}


def test_search_keeps_only_twice_drafts_per_day(person):
    update_user(person, {"drafts_per_day": 5})
    offers = [offer(str(i), sales=10 ** (i % 5), commission=f"0.0{i % 9 + 1}") for i in range(40)]
    assert ingest_offers(person, StubConnector({"a": offers})) == 10
    kept = saved(person)
    assert len(kept) == 10
    best = sorted(offers, key=lambda o: ingest.offer_score(o), reverse=True)[:10]
    assert set(kept) == {o.external_id for o in best}
    assert all(p.score is not None and p.commission_rate > 0 for p in kept.values())


def test_the_same_product_from_two_keywords_is_saved_once(person):
    set_category(person, ["a", "b"])
    assert ingest_offers(person, StubConnector({"a": [offer("1")], "b": [offer("1")]})) == 1
    assert list(saved(person)) == ["1"]


def test_disabled_categories_are_skipped(person):
    set_category(person, ["a"], enabled=False)
    assert ingest_offers(person, StubConnector({"a": [offer("1")]})) == 0


def test_excluded_products_are_not_saved_again(person):
    ingest_offers(person, StubConnector({"a": [offer("1")]}))
    p = catalog.get_product(person, "fixture_1")
    p.excluded = True
    catalog.save_product(person, p)
    update_user(person, {"drafts_per_day": 1})
    ingest_offers(person, StubConnector({"a": [offer("1", sales=99999), offer("2", sales=10)]}))
    assert set(saved(person)) == {"1", "2"} and saved(person)["1"].excluded


def test_pinned_products_are_refreshed_even_if_not_top(person):
    ingest_offers(person, StubConnector({"a": [offer("1", price="40")]}))
    p = catalog.get_product(person, "fixture_1")
    p.pinned = True
    catalog.save_product(person, p)
    update_user(person, {"drafts_per_day": 1})
    strong = [offer(str(i), sales=99999) for i in range(2, 6)]
    ingest_offers(person, StubConnector({"a": strong + [offer("1", price="35", sales=1)]}))
    pinned = catalog.get_product(person, "fixture_1")
    assert pinned.price == Decimal("35") and pinned.score > 10  # refreshed, and pinned stays on top


def test_search_reads_at_most_thirty_product_docs(person, monkeypatch):
    calls = []
    real = catalog.get_products
    monkeypatch.setattr(ingest.catalog, "get_products", lambda db, ids: calls.append(len(ids)) or real(db, ids))
    ingest_offers(person, StubConnector({"a": [offer(str(i)) for i in range(80)]}))
    assert calls and max(calls) <= 30 and len(calls) == 1


def test_a_failing_keyword_keeps_the_rest_and_reports(person):
    set_category(person, ["a", "b"])
    with pytest.raises(RuntimeError, match="1 of 2 keywords failed"):
        ingest_offers(person, StubConnector({"a": [offer("1")]}, fail_on="b"))
    assert list(saved(person)) == ["1"]


def test_saved_products_keep_the_offer_details(person):
    from dataclasses import replace
    from datetime import UTC, datetime

    end = datetime(2026, 12, 31, tzinfo=UTC)
    o = replace(offer("x"), discount_rate=40, shop_type=(1,), period_end=end, category_ids=(100636, 100717, 0),
                shop_id="9", shopee_commission_rate=Decimal("0.03"), price_max=Decimal("59.90"))
    ingest_offers(person, StubConnector({"a": [o]}))
    p = saved(person)["x"]
    assert (p.discount_rate, p.shop_type, p.period_end, p.category_ids) == (40, [1], end, [100636, 100717, 0])
    assert (p.shop_id, p.shopee_commission_rate, p.price_max) == ("9", Decimal("0.03"), Decimal("59.90"))
