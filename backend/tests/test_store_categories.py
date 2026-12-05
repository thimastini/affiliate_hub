"""A person's categories (replacing niches) and the shared list of Shopee's categories."""

from datetime import UTC, datetime
from decimal import Decimal

from app.jobs.drafting import build_drafts
from app.store import catalog, categories, drafts
from app.store.records import Category, Product, ShopeeCategory
from app.store.users import ensure_user

NOW = datetime(2026, 12, 3, 12, tzinfo=UTC)


def test_new_people_start_with_the_five_default_categories_on(db):
    ensure_user(db.client, db.uid, "u1@example.com", "Test")
    found = categories.of(db)
    assert {c.id for c in found} == set(categories.DEFAULTS)
    assert all(c.enabled and not c.keywords and c.subcategories == categories.TOP.get(c.id, []) for c in found)


def test_save_replaces_the_list(db):
    categories.save(db, [Category(id="100636", keywords=["organizador"]), Category(id="100631", enabled=False)])
    categories.save(db, [Category(id="100630", subcategories=["100700"], mood="lofi")])
    (only,) = categories.of(db)
    assert (only.id, only.subcategories, only.mood) == ("100630", ["100700"], "lofi")
    assert categories.get(db, "100636") is None
    assert categories.of(db, enabled_only=True) == [only]


def test_shared_list_is_outside_every_account(db):
    categories.save_shared(db.client, [ShopeeCategory(id="100636", level=1, parent=None, name_en="Home & Living",
                                                      name_pt="Casa e Decoração")])
    assert db.client.collection("shopee_categories").document("100636").get().exists
    assert not db.col("shopee_categories").document("100636").get().exists
    assert categories.name(db.client, "100636") == "Casa e Decoração"
    assert categories.name(db.client, "999") == ""


def test_seed_loads_thirty_top_level_categories_once(db):
    categories.seed_shared_if_empty(db.client)
    first = categories.shared(db.client)
    assert sum(1 for c in first.values() if c.level == 1) == 30
    assert all(first[i].name_pt for i in categories.DEFAULTS)
    categories.save_shared(db.client, [ShopeeCategory(id="100636", level=1, parent=None, name_en="x", name_pt="Meu nome")])
    categories.seed_shared_if_empty(db.client)  # not empty any more: nothing is overwritten
    assert categories.name(db.client, "100636") == "Meu nome"


def test_seed_names_the_old_vehicle_category_apart_from_the_new_one(db):
    # Shopee runs two vehicle trees: 100640 "Automobiles" and 102187 "Spare Parts and Accessories for Vehicles",
    # which the weekly refresh names "Peças e Acessórios para Veículos". The same name twice looked like a duplicate.
    categories.seed_shared_if_empty(db.client)
    assert categories.name(db.client, "100640") == "Automóveis"
    top = [c.name_pt for c in categories.shared(db.client).values() if c.level == 1]
    assert len(top) == len(set(top))


def test_a_removed_category_doesnt_break_drafting_or_products(db):
    ensure_user(db.client, db.uid, "u1@example.com", "Test")
    categories.save(db, [Category(id="100636")])
    catalog.save_product(db, Product(id="fixture_x", program="fixture", external_id="x", title="Pet bed",
                                     url="https://x", price=Decimal("40"), category_id="100631", score=0.9, seen_at=NOW))
    total, items = catalog.list_products(db)
    assert total == 1 and items[0].category_id == "100631"
    assert build_drafts(db, program="fixture", now=NOW) == 0
    assert drafts.created_since(db, NOW.replace(hour=0)) == 0


def test_every_category_with_something_to_sell_has_top_subcategories(db):
    categories.seed_shared_if_empty(db.client)
    l1s = {cid for cid, c in categories.shared(db.client).items() if c.level == 1}
    nothing_to_sell = {"100531", "100642"}  # Delivery de Comida: no offers; Ingressos e Vouchers: donations and junk
    assert sorted(l1s - nothing_to_sell - categories.TOP.keys()) == []


def test_the_seed_names_every_top_subcategory_under_its_category(db):
    categories.seed_shared_if_empty(db.client)
    found = categories.shared(db.client)
    assert all(s in found and found[s].name_pt and found[s].parent == c for c, subs in categories.TOP.items() for s in subs)
