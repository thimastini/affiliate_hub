"""Niches and products in Firestore."""

from decimal import Decimal

from app.store import catalog
from app.store.records import Niche, Product


def _p(i, niche="n1", score=0.5, **kw):
    return Product(id=catalog.product_id("shopee", str(i)), program="shopee", external_id=str(i), title=f"Item {i}",
                   url=f"https://s/{i}", niche_id=niche, score=score, price=Decimal(i), **kw)


def test_niches_round_trip_and_replace(db):
    catalog.save_niches(db, [Niche(id="n1", name="Casa", keywords=["a"]), Niche(id="n2", name="Pet", enabled=False)])
    assert [n.name for n in catalog.niches(db)] == ["Casa", "Pet"]
    assert [n.id for n in catalog.niches(db, enabled_only=True)] == ["n1"]
    catalog.save_niches(db, [Niche(id="n2", name="Pet")])  # n1 dropped
    assert [n.id for n in catalog.niches(db)] == ["n2"]


def test_get_products_reads_many_at_once(db):
    for i in range(3):
        catalog.save_product(db, _p(i))
    got = catalog.get_products(db, [catalog.product_id("shopee", "0"), catalog.product_id("shopee", "2"), "shopee_x"])
    assert sorted(got) == ["shopee_0", "shopee_2"]


def test_list_products_sorts_filters_counts_and_searches(db):
    for i, (niche, score) in enumerate([("n1", 0.9), ("n1", 0.2), ("n2", 0.5)]):
        catalog.save_product(db, _p(i, niche, score))
    total, items = catalog.list_products(db, niche_id="n1", sort="score", limit=50)
    assert total == 2 and [p.id for p in items] == ["shopee_0", "shopee_1"]
    total, items = catalog.list_products(db, sort="price", limit=2)
    assert total == 3 and [p.price for p in items] == [Decimal(0), Decimal(1)]
    total, items = catalog.list_products(db, q="item 2")
    assert total == 1 and items[0].id == "shopee_2"


def test_best_unposted_skips_excluded_and_recent(db):
    catalog.save_product(db, _p(1, score=0.9, excluded=True))
    catalog.save_product(db, _p(2, score=0.8))
    catalog.save_product(db, _p(3, score=0.7))
    catalog.save_product(db, _p(4, score=0.6))
    best = catalog.best_unposted(db, "n1", exclude_ids={"shopee_2"}, limit=2)
    assert [p.id for p in best] == ["shopee_3", "shopee_4"]
