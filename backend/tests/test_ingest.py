"""Quality-first product search: score everything Shopee returns, keep only the best."""

from decimal import Decimal

import pytest

from app.connectors.base import Offer
from app.jobs import ingest
from app.jobs.ingest import ingest_offers
from app.services import integrations
from app.store import catalog, drafts
from app.store import categories
from app.store.records import Category, Draft, Product
from app.store.users import ensure_user, update_user


def offer(ext, price="49.90", sales=100, rating=4.8, commission="0.05", extra="0", cats=()):
    return Offer(ext, f"P{ext}", f"https://shopee.com.br/{ext}", "img", Decimal(price), rating, sales,
                 "Loja", Decimal(commission), Decimal(extra), category_ids=tuple(cats))


def test_the_sellers_extra_is_already_inside_the_commission_rate():
    """Shopee's commissionRate is the total: 0.13 = 0.03 Shopee + 0.10 seller. Adding the extra again counted it twice."""
    assert ingest.offer_score(offer("a", commission="0.13", extra="0.10")) == ingest.offer_score(offer("b", commission="0.13"))


class StubConnector:
    """Offers by keyword, by category id (as Shopee's productCatId filter) and for Top Performing."""
    program = "fixture"

    def __init__(self, by_keyword, fail_on=None, by_category=None, top=()):
        self.by_keyword, self.fail_on = by_keyword, fail_on
        self.by_category, self.top = by_category or {}, list(top)
        self.calls = []

    def fetch_offers(self, keyword, page, category_id=None, ams_only=False, top=False):
        self.calls.append((keyword, category_id, ams_only, top))
        if (keyword or category_id or ("top" if top else None)) == self.fail_on:
            raise RuntimeError("boom")
        if page > 1:
            return [], False
        if top:
            return self.top, False
        if category_id:
            return self.by_category.get(category_id, []), False
        return self.by_keyword.get(keyword, []), False


@pytest.fixture(autouse=True)
def no_pause(monkeypatch):
    monkeypatch.setattr(ingest, "RETRY_PAUSE", 0)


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
    passing = [o for o in offers if ingest.passes_floors(o)]
    best = sorted(passing, key=lambda o: ingest.offer_score(o), reverse=True)[:10]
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
    ingest_offers(person, StubConnector({"a": [offer("1", sales=99999), offer("2", sales=60)]}))  # 2 passes the floors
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
    failed = []
    assert ingest_offers(person, StubConnector({"a": [offer("1")]}, fail_on="b"), failed=failed) == 1
    assert failed == ["b", "b (comissão extra)"]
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



def test_category_products_join_their_category_without_a_keyword(person):
    set_category(person, [])
    stub = StubConnector({}, by_category={"n1": [offer("c", cats=(1, 2, 0))]})
    ingest_offers(person, stub)
    assert saved(person)["c"].category_id == "n1"
    assert ("n1" in [c[1] for c in stub.calls]) and (None, "n1", True, False) in stub.calls  # L1: seller-backed


def test_chosen_subcategories_narrow_category_and_top_performing_results(person):
    categories.save(person, [Category(id="100636", subcategories=["100709"])])
    stub = StubConnector({}, by_category={"100709": [offer("sub", cats=(100636, 100709, 0))]},
                         top=[offer("in", cats=(100636, 100709, 0)), offer("out", cats=(100636, 100711, 0))])
    ingest_offers(person, stub)
    assert set(saved(person)) == {"sub", "in"}
    assert (None, "100709", False, False) in stub.calls and not any(c[1] == "100636" for c in stub.calls)
    assert saved(person)["sub"].subcategory_id == "100709"


def test_top_performing_keeps_only_enabled_categories(person):
    categories.save(person, [Category(id="100636"), Category(id="100631", enabled=False)])
    stub = StubConnector({}, top=[offer("home", cats=(100636, 100709, 0)), offer("pet", cats=(100631, 100800, 0)),
                                  offer("none")])
    ingest_offers(person, stub)
    assert set(saved(person)) == {"home"} and saved(person)["home"].category_id == "100636"


def test_keyword_results_stay_in_their_category_and_ignore_subcategories(person):
    categories.save(person, [Category(id="100636", subcategories=["100709"], keywords=["toalha"])])
    stub = StubConnector({"toalha": [offer("k", cats=(100631, 100800, 0))]})
    ingest_offers(person, stub)
    p = saved(person)["k"]
    assert (p.category_id, p.subcategory_id) == ("100636", "100800")
    assert ("toalha", None, True, False) in stub.calls  # the seller-backed search by the same word


def test_floors_drop_unrated_low_rated_and_little_sold_offers(person):
    offers = [offer("ok"), offer("unrated", rating=0.0), offer("low", rating=4.4), offer("few", sales=49),
              offer("edge", rating=4.5, sales=50)]
    ingest_offers(person, StubConnector({"a": offers}))
    assert set(saved(person)) == {"ok", "edge"}


def test_an_offer_without_category_ids_is_kept_only_from_a_keyword(person):
    stub = StubConnector({"a": [offer("kw")]}, top=[offer("top")])
    ingest_offers(person, stub)
    assert set(saved(person)) == {"kw"}


def test_pinned_products_refresh_even_below_the_floors(person):
    ingest_offers(person, StubConnector({"a": [offer("1")]}))
    p = catalog.get_product(person, "fixture_1")
    p.pinned = True
    catalog.save_product(person, p)
    ingest_offers(person, StubConnector({"a": [offer("1", price="30", rating=4.0, sales=3)]}))
    assert catalog.get_product(person, "fixture_1").price == Decimal("30")


def test_one_failing_source_keeps_the_rest_and_reports(person):
    stub, failed = StubConnector({"a": [offer("kw")]}, fail_on="top"), []
    ingest_offers(person, stub, failed=failed)
    assert failed == ["Top Performing"]
    assert list(saved(person)) == ["kw"]


def test_the_run_fails_when_half_the_searches_or_more_fail(person):
    # 4 searches: the category, Top Performing, "a" and "a" with the seller's extra
    with pytest.raises(RuntimeError, match=r"2 of 4 searches failed: a, a \(comissão extra\)"):
        ingest_offers(person, StubConnector({}, fail_on="a"))


class FlakyOnce:
    """Keyword "b" has two pages; the second fails the first time it's asked for."""
    program = "fixture"

    def __init__(self):
        self.calls, self.failed = [], False

    def fetch_offers(self, keyword, page, category_id=None, ams_only=False, top=False):
        self.calls.append((keyword, page, ams_only))
        if keyword != "b" or ams_only:
            return [], False
        if page == 2 and not self.failed:
            self.failed = True
            raise RuntimeError("System Error (code 10000)")
        return [offer(str(page))], page == 1


def test_a_search_that_fails_is_tried_again_at_the_end_from_its_page(person):
    set_category(person, ["b"])
    shopee, failed = FlakyOnce(), []
    assert ingest_offers(person, shopee, failed=failed) == 2
    assert failed == []
    assert shopee.calls[-1] == ("b", 2, False) and shopee.calls.count(("b", 1, False)) == 1


def test_subcategories_met_in_searches_join_the_shared_list(person):
    ingest_offers(person, StubConnector({"a": [offer("1", cats=(100636, 100799, 0))]}))
    assert categories.shared(person.client)["100799"].parent == "100636"


def test_saved_products_stay_at_twice_drafts_per_day_across_sources(person):
    update_user(person, {"drafts_per_day": 2})
    categories.save(person, [Category(id="100636", keywords=["a"])])
    many = lambda tag: [offer(f"{tag}{i}", cats=(100636, 100709, 0)) for i in range(10)]
    assert ingest_offers(person, StubConnector({"a": many("k")}, by_category={"100636": many("c")}, top=many("t"))) == 4


def test_a_new_person_in_test_mode_finds_sample_products_in_their_default_subcategories(db):
    from app.connectors.fixture import FixtureConnector

    ensure_user(db.client, db.uid, "u1@example.com", "Test")  # defaults: top subcategories, no keywords
    assert ingest_offers(db, FixtureConnector()) > 0
    _, items = catalog.list_products(db, limit=200)
    assert {p.category_id for p in items} <= set(categories.DEFAULTS)
    assert {p.subcategory_id for p in items} & {s for c in categories.DEFAULTS for s in categories.TOP[c]}


class Watching(StubConnector):
    """Notes which products were already saved each time a search starts."""

    def __init__(self, db, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.db, self.seen = db, {}

    def fetch_offers(self, keyword, page, **kwargs):
        self.seen.setdefault(keyword, set(saved(self.db)))
        return super().fetch_offers(keyword, page, **kwargs)


def test_products_appear_while_the_searches_go_on(person):
    set_category(person, ["a", "b"])
    shopee = Watching(person, {"a": [offer("1")], "b": [offer("2")]})
    assert ingest_offers(person, shopee) == 2
    assert shopee.seen["b"] == {"1"}  # saved before the next search started, not at the end


def test_a_product_pushed_out_mid_run_goes_and_older_ones_wait_for_the_end(person):
    ingest_offers(person, StubConnector({"a": [offer("old", sales=60)]}))
    update_user(person, {"drafts_per_day": 1})  # keeps 2
    set_category(person, ["a", "b"])
    shopee = Watching(person, {"a": [offer("old", sales=60), offer("1", sales=60)],
                               "b": [offer("2", sales=99999), offer("3", sales=99999)]})
    assert ingest_offers(person, shopee) == 2
    assert shopee.seen["b"] == {"old", "1"}  # the list never empties while the searches go on
    assert set(saved(person)) == {"2", "3"}  # "1" lost its place at once; "old", from before, went at the end


def test_a_run_with_a_few_failed_searches_succeeds_and_names_them(person):
    from app.scheduler import JobContext, _ingest

    set_category(person, ["a", "b"])
    integrations.set_enabled(person, "shopee", True)  # new accounts start with it off
    message = _ingest(person, JobContext(connector=StubConnector({"a": [offer("1")]}, fail_on="b")))
    assert message == "1 products saved; 2 searches failed twice: b, b (comissão extra)"


def stored(db, ext, **fields):
    catalog.save_product(db, Product(id=f"fixture_{ext}", program="fixture", external_id=ext, title=ext, url="https://x",
                                     price=Decimal("40"), category_id="n1", **fields))


def test_each_run_replaces_the_list_but_keeps_pinned_excluded_and_drafted_products(person):
    for ext in ("old", "published"):
        stored(person, ext)
    stored(person, "pin", pinned=True)
    stored(person, "ex", excluded=True)
    for ext, status in (("pending", "pending"), ("approved", "approved"), ("failed", "failed"), ("published", "published")):
        if ext != "published":
            stored(person, ext)
        drafts.save(person, Draft(id="", product_id=f"fixture_{ext}", channel="telegram", text="x", status=status))
    ingest_offers(person, StubConnector({"a": [offer("new")]}))
    assert set(saved(person)) == {"new", "pin", "ex", "pending", "approved", "failed"}


def test_a_run_with_a_failed_search_or_nothing_found_removes_nothing(person):
    stored(person, "old")
    set_category(person, ["a", "b"])
    ingest_offers(person, StubConnector({"a": [offer("new")]}, fail_on="b"))
    ingest_offers(person, StubConnector({}))
    assert set(saved(person)) == {"old", "new"}
