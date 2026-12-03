"""The weekly refresh of Shopee's category list, shared by everyone."""

from datetime import UTC, datetime, timedelta

import pytest

from app.services import categories as refresh_service
from app.store import categories
from app.store.records import ShopeeCategory

NOW = datetime(2026, 12, 7, 5, tzinfo=UTC)


class StubShopee:
    def __init__(self, top, feed, fail=False):
        self.top, self.feed, self.fail = top, feed, fail

    def fetch_top_categories(self):
        return self.top

    def fetch_feed_categories(self):
        if self.fail:
            raise RuntimeError("System Error")
        return self.feed


class StubTranslator:
    def __init__(self):
        self.calls = []

    def __call__(self, names):
        self.calls.append(sorted(names))
        return {n: f"pt:{n}" for n in names}


TOP = [("100636", "Home & Living"), ("100631", "Pets")]
FEED = [("100636", "Home & Living", "100709", "Bathrooms"), ("100631", "Pets", "100800", "Pet Food")]


def test_refresh_adds_new_categories_and_translates_once(fs):
    translate = StubTranslator()
    refresh_service.refresh(fs, StubShopee(TOP, FEED), translate, NOW)
    found = categories.shared(fs)
    assert found["100709"].parent == "100636" and found["100709"].level == 2
    assert found["100709"].name_pt == "pt:Bathrooms" and found["100636"].name_pt == "pt:Home & Living"
    refresh_service.refresh(fs, StubShopee(TOP, FEED), translate, NOW + timedelta(days=7))
    assert len(translate.calls) == 1  # known names aren't translated again


def test_known_portuguese_names_are_kept(fs):
    categories.save_shared(fs, [ShopeeCategory(id="100636", level=1, name_en="Home & Living", name_pt="Casa e Decoração")])
    refresh_service.refresh(fs, StubShopee(TOP, FEED), StubTranslator(), NOW)
    assert categories.name(fs, "100636") == "Casa e Decoração"


def test_a_category_is_gone_only_after_three_missed_refreshes(fs):
    translate = StubTranslator()
    refresh_service.refresh(fs, StubShopee(TOP, FEED), translate, NOW)
    without_pets = StubShopee(TOP[:1], FEED[:1])
    for week in (1, 2):
        refresh_service.refresh(fs, without_pets, translate, NOW + timedelta(days=7 * week))
        assert categories.shared(fs)["100631"].gone_since is None
    refresh_service.refresh(fs, without_pets, translate, NOW + timedelta(days=21))
    assert categories.shared(fs)["100631"].gone_since == NOW + timedelta(days=21)
    refresh_service.refresh(fs, StubShopee(TOP, FEED), translate, NOW + timedelta(days=28))
    back = categories.shared(fs)["100631"]
    assert back.gone_since is None and back.misses == 0


def test_refresh_keeps_the_list_when_shopee_fails(fs):
    refresh_service.refresh(fs, StubShopee(TOP, FEED), StubTranslator(), NOW)
    before = categories.shared(fs)
    with pytest.raises(RuntimeError):
        refresh_service.refresh(fs, StubShopee([], [], fail=True), StubTranslator(), NOW + timedelta(days=7))
    assert categories.shared(fs) == before


def test_without_a_translator_the_english_name_is_used(fs):
    refresh_service.refresh(fs, StubShopee(TOP, FEED), None, NOW)
    assert categories.name(fs, "100800") == "Pet Food"


def test_subcategories_seen_in_searches_join_the_list_without_a_name_until_one_turns_up(fs):
    refresh_service.seen_subcategories(fs, {("100636", "100799")}, NOW)
    found = categories.shared(fs)["100799"]
    assert (found.level, found.parent, found.name_pt) == (2, "100636", "")
    refresh_service.refresh(fs, StubShopee(TOP, FEED + [("100636", "Home & Living", "100799", "Garden")]),
                            StubTranslator(), NOW)
    assert categories.name(fs, "100799") == "pt:Garden"


def test_a_subcategory_seen_in_searches_is_not_counted_as_missed(fs):
    translate = StubTranslator()
    refresh_service.refresh(fs, StubShopee(TOP, FEED), translate, NOW)
    for week in (1, 2, 3):
        refresh_service.seen_subcategories(fs, {("100631", "100800")}, NOW + timedelta(days=7 * week - 1))
        refresh_service.refresh(fs, StubShopee(TOP, FEED[:1]), translate, NOW + timedelta(days=7 * week))
    assert categories.shared(fs)["100800"].gone_since is None


def test_names_are_translated_in_small_batches_and_a_failed_batch_retries_next_week(fs):
    feed = [("100636", "Home & Living", str(200000 + i), f"Sub {i}") for i in range(90)]
    calls = []

    def translate(names):
        calls.append(len(names))
        if len(calls) == 2:
            raise RuntimeError("truncated JSON")
        return {n: f"pt:{n}" for n in names}

    refresh_service.refresh(fs, StubShopee(TOP, feed), translate, NOW)
    assert max(calls) <= refresh_service.TRANSLATE_BATCH
    found = categories.shared(fs)
    named = [c for c in found.values() if c.name_pt.startswith("pt:")]
    unnamed = [c for c in found.values() if not c.name_pt]
    assert named and unnamed  # the failed batch stays unnamed (hidden from pickers), not English for good
    calls.clear()
    refresh_service.refresh(fs, StubShopee(TOP, feed), lambda names: {n: f"pt:{n}" for n in names}, NOW + timedelta(days=7))
    assert all(c.name_pt for c in categories.shared(fs).values())


def test_an_empty_feed_list_doesnt_count_subcategories_as_missed(fs):
    refresh_service.refresh(fs, StubShopee(TOP, FEED), StubTranslator(), NOW)
    for week in (1, 2, 3):
        refresh_service.refresh(fs, StubShopee(TOP, []), StubTranslator(), NOW + timedelta(days=7 * week))
    found = categories.shared(fs)
    assert (found["100709"].misses, found["100709"].gone_since) == (0, None)
