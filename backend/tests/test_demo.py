"""Test-mode data is deleted in one go, so it never mixes with real data (services/demo.py)."""

from datetime import UTC, datetime
from decimal import Decimal

from app.services import demo
from app.services.links import MANUAL
from app.services.media import media_root
from app.store import catalog, drafts, posts
from app.store.records import Conversion, Draft, Post, Product

NOW = datetime(2026, 12, 3, 12, tzinfo=UTC)


def product(db, program):
    p = Product(id=catalog.product_id(program, "1"), program=program, external_id="1", title="t", url="https://x",
                image_url="", price=Decimal(10))
    catalog.save_product(db, p)
    return p


def draft(db, product_id, status="published"):
    d = drafts.save(db, Draft(id="", product_id=product_id, channel="telegram", text="t", status=status, created_at=NOW))
    folder = media_root(db.uid) / d.id
    folder.mkdir(parents=True)
    (folder / "a.jpg").write_bytes(b"x")
    return d


def post(db, d, program, external_id):
    return posts.create(db, Post(number=0, draft_id=d.id, channel="telegram", program=program,
                                 external_post_id=external_id, product_id=d.product_id))


def test_sample_products_and_simulated_posts_go_with_everything_made_from_them(db):
    sample, real = product(db, "fixture"), product(db, "shopee")
    sample_draft = draft(db, sample.id, status="pending")
    simulated = draft(db, real.id)
    post(db, simulated, "shopee", "dry-run-abc")
    published = draft(db, real.id)
    real_post = post(db, published, "shopee", "123")
    copied = draft(db, real.id)
    post(db, copied, "shopee", MANUAL)  # a link handed out by hand
    sample_post = post(db, draft(db, sample.id), "fixture", "dry-run-def")
    for program in ("fixture", "shopee"):
        posts.save_conversion(db, Conversion(id="", program=program, external_order_id="o1", sub_id="s",
                                             order_value=Decimal(50), commission=Decimal(5), status="completed",
                                             ordered_at=NOW))

    gone = demo.clear(db)

    assert gone == {"products": 1, "drafts": 3, "posts": 2, "conversions": 1}
    assert catalog.get_product(db, sample.id) is None and catalog.get_product(db, real.id) is not None
    assert drafts.get(db, sample_draft.id) is None and drafts.get(db, simulated.id) is None
    assert not (media_root(db.uid) / simulated.id).exists()
    assert drafts.get(db, published.id) and drafts.get(db, copied.id)
    assert (media_root(db.uid) / published.id).exists()
    assert posts.get(db, real_post.number) and posts.get(db, sample_post.number) is None
    assert [c.program for c in posts.conversions_between(db, datetime(2026, 1, 1, tzinfo=UTC), datetime(2027, 1, 1, tzinfo=UTC))] == ["shopee"]
    assert demo.clear(db) == {"products": 0, "drafts": 0, "posts": 0, "conversions": 0}


def test_the_api_clears_it_and_reports_what_went(client, db):
    product(db, "fixture")
    assert client.delete("/api/demo-data").json() == {"products": 1, "drafts": 0, "posts": 0, "conversions": 0}
