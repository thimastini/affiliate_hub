from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.jobs.drafting import REPOST_AFTER, build_drafts
from app.services.drafts import approve_draft, expire_stale_drafts, format_brl
from app.store import catalog, categories, drafts
from app.store.records import Category, Draft, Product
from app.store.users import ensure_user, update_user

NOW = datetime(2026, 12, 1, 15, 0, tzinfo=UTC)  # 12:00 in São Paulo


def test_format_brl_thousands():
    assert format_brl(Decimal("1234.5")) == "R$ 1.234,50"


@pytest.fixture
def person(db):
    ensure_user(db.client, db.uid, "u1@example.com", "Test")
    categories.save(db, [Category(id=f"n{i}", keywords=["k"]) for i in (1, 2, 3)])
    return db


def add_products(db, category_id, scores, program="fixture"):
    for i, s in enumerate(scores):
        catalog.save_product(db, Product(id=f"{program}_{category_id}_{i}", program=program, external_id=f"{category_id}_{i}",
                                         title=f"P {category_id} {i}", url="https://x", price=Decimal("10"),
                                         category_id=category_id, score=s, seen_at=NOW))


def per_category(db):
    counts = {}
    for d in drafts.list_drafts(db, None):
        category = catalog.get_product(db, d.product_id).category_id
        counts[category] = counts.get(category, 0) + 1
    return [counts.get(n, 0) for n in ("n1", "n2", "n3")]


def test_drafts_per_day_is_a_total_shared_in_turns(person):
    for n in ("n1", "n2", "n3"):
        add_products(person, n, [0.9, 0.8, 0.7, 0.6])
    assert build_drafts(person, now=NOW) == 5
    assert per_category(person) == [2, 2, 1]


def test_a_category_with_only_weak_products_passes_its_turn(person):
    add_products(person, "n1", [0.9, 0.8, 0.7])
    add_products(person, "n2", [0.2, 0.1])
    add_products(person, "n3", [0.9, 0.25])
    assert build_drafts(person, now=NOW) == 4
    assert per_category(person) == [3, 0, 1]


def test_the_daily_total_counts_drafts_already_made_today(person):
    add_products(person, "n1", [0.9, 0.8, 0.7, 0.6, 0.5, 0.45])
    update_user(person, {"drafts_per_day": 3})
    assert build_drafts(person, now=NOW) == 3
    assert build_drafts(person, now=NOW + timedelta(hours=1)) == 0
    assert build_drafts(person, now=NOW + timedelta(days=1)) == 3  # a new São Paulo day


def test_products_drafted_recently_are_not_drafted_again(person):
    add_products(person, "n1", [0.9, 0.8])
    update_user(person, {"drafts_per_day": 1})
    build_drafts(person, now=NOW)
    build_drafts(person, now=NOW + timedelta(days=1))
    assert sorted(d.product_id for d in drafts.list_drafts(person, None)) == ["fixture_n1_0", "fixture_n1_1"]


def _post(db, product_id, when, external="12345"):
    from app.store import posts
    from app.store.records import Post

    posts.create(db, Post(number=0, draft_id="d", channel="telegram", external_post_id=external,
                          published_at=when, product_id=product_id))


def test_a_simulated_posts_cooldown_runs_from_the_post_not_its_draft(person):
    add_products(person, "n1", [0.9])
    drafts.save(person, Draft(id="", product_id="fixture_n1_0", channel="telegram", text="t", status="published",
                              created_at=NOW - timedelta(days=30)))
    _post(person, "fixture_n1_0", NOW - timedelta(days=REPOST_AFTER.days - 1), external="dry-run-1")  # test mode
    assert build_drafts(person, now=NOW) == 0
    assert build_drafts(person, now=NOW + timedelta(days=2)) == 1  # the cooldown is over


def test_a_product_that_went_out_is_never_drafted_again_automatically(person):
    add_products(person, "n1", [0.9])
    _post(person, "fixture_n1_0", NOW - timedelta(days=90))
    assert build_drafts(person, now=NOW) == 0


def test_a_copy_made_by_hand_starts_the_cooldown_too(person):
    add_products(person, "n1", [0.9])
    _post(person, "fixture_n1_0", NOW - timedelta(days=1), external="manual")
    assert build_drafts(person, now=NOW) == 0


def test_a_draft_still_waiting_blocks_a_new_one_however_old(person):
    add_products(person, "n1", [0.9])
    drafts.save(person, Draft(id="", product_id="fixture_n1_0", channel="telegram", text="t", status="approved",
                              created_at=NOW - timedelta(days=60)))
    assert build_drafts(person, now=NOW) == 0


def test_only_the_given_programs_products_are_drafted(person):
    add_products(person, "n1", [0.9], program="shopee")
    add_products(person, "n1", [0.5], program="fixture")
    assert build_drafts(person, program="fixture", now=NOW) == 1
    assert [d.product_id for d in drafts.list_drafts(person, None)] == ["fixture_n1_0"]


def test_new_drafts_get_template_copy_without_a_model(person):
    add_products(person, "n1", [0.9])
    build_drafts(person, now=NOW)
    d = drafts.list_drafts(person, None)[0]
    assert d.status == "pending" and d.channel == "telegram" and d.content


def make_draft(db, status, hours_ago, seen_hours_ago):
    add_products(db, "n1", [0.9])
    p = catalog.get_product(db, "fixture_n1_0")
    p.seen_at = NOW - timedelta(hours=seen_hours_ago)
    catalog.save_product(db, p)
    return drafts.save(db, Draft(id="", product_id=p.id, channel="telegram", text="t", status=status,
                                 approved_at=NOW - timedelta(hours=hours_ago),
                                 created_at=NOW - timedelta(hours=hours_ago)))


def test_approved_drafts_expire_when_the_price_is_older_than_48h(person):
    d = make_draft(person, "approved", 1, seen_hours_ago=47)
    assert expire_stale_drafts(person, NOW) == 0
    p = catalog.get_product(person, d.product_id)
    p.seen_at = NOW - timedelta(hours=49)
    catalog.save_product(person, p)
    assert expire_stale_drafts(person, NOW) == 1
    assert drafts.get(person, d.id).status == "expired"


def test_pending_drafts_expire_after_7_days(person):
    old = make_draft(person, "pending", 24 * 7 + 1, seen_hours_ago=1)
    new = drafts.save(person, Draft(id="", product_id=old.product_id, channel="telegram", text="t", created_at=NOW))
    assert expire_stale_drafts(person, NOW) == 1
    assert (drafts.get(person, old.id).status, drafts.get(person, new.id).status) == ("expired", "pending")


def test_approving_takes_the_next_free_slot(person):
    a = make_draft(person, "pending", 1, seen_hours_ago=1)
    b = drafts.save(person, Draft(id="", product_id=a.product_id, channel="telegram", text="t", created_at=NOW))
    first = approve_draft(person, a.id, now=NOW)
    second = approve_draft(person, b.id, now=NOW)
    assert first.scheduled_for == NOW  # 12:00 São Paulo is a free slot
    assert second.scheduled_for == first.scheduled_for + timedelta(hours=3)
    assert drafts.get(person, a.id).status == "approved"


def test_default_day_posts_at_the_researched_peaks(person):
    """09h, lunch, afternoon, early evening and 21h (docs/16-posting-times.md): five slots for five drafts a day."""
    from app.services.drafts import SP, next_free_slot
    after = datetime(2026, 12, 3, 0, 0, tzinfo=SP)
    hours = []
    for i in range(6):
        slot = next_free_slot(person, "telegram", after)
        hours.append(slot.astimezone(SP).strftime("%d %H:%M"))
        drafts.save(person, Draft(id="", product_id="p", channel="telegram", text="t", status="approved", scheduled_for=slot))
    assert hours == ["03 09:00", "03 12:00", "03 15:00", "03 18:00", "03 21:00", "04 09:00"]


def test_approving_a_missing_draft_raises(person):
    with pytest.raises(LookupError):
        approve_draft(person, "nope", now=NOW)
