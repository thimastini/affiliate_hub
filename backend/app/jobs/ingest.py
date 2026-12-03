"""Quality-first product search.

Every keyword's offers are scored in memory and only the best are saved: about twice the person's
drafts per day, so a rejected draft has a spare. Pinned products are refreshed whenever they show up.
This keeps Firestore writes to a few dozen a day instead of thousands.
"""

from decimal import Decimal

from google.cloud.firestore_v1.base_query import FieldFilter

from app.connectors.base import Connector, Offer
from app.services.scoring import PINNED_BOOST, score
from app.store import Db, catalog, categories
from app.store.records import Product
from app.store.users import DEFAULT_DRAFTS_PER_DAY, user
from app.timeutil import now_utc

READ_TOP = 30  # candidates checked against what's stored (excluded, pinned): one read each


def offer_score(o: Offer) -> float | None:
    if not o.price or o.price <= 0:
        return None
    # commission_rate is the total: the seller's extra is inside it
    return score(o.price, o.rating or 0.0, o.sales or 0, o.commission_rate, o.discount_rate, 1 in o.shop_type)


def product_score(p: Product) -> float | None:
    """A stored product's score: None when excluded or unpriced; pinned ones rank above everything."""
    if p.excluded or not p.price or p.price <= 0:
        return None
    s = score(p.price, p.rating or 0.0, p.sales or 0, p.commission_rate, p.discount_rate, 1 in p.shop_type)
    return s + PINNED_BOOST if p.pinned else s


def ingest_offers(db: Db, connector: Connector, max_pages: int = 3) -> int:
    """Search every enabled category's keywords and save the best offers. Returns how many were saved."""
    keep = 2 * int(user(db).get("drafts_per_day") or DEFAULT_DRAFTS_PER_DAY)
    candidates: dict[str, tuple[Offer, str]] = {}  # external ID → (offer, category ID); the first category wins
    failed: list[tuple[str, Exception]] = []
    chosen_categories = categories.of(db, enabled_only=True)
    total = sum(len(c.keywords) for c in chosen_categories)
    for category in chosen_categories:
        for keyword in category.keywords:
            try:
                for page in range(1, max_pages + 1):
                    offers, has_next = connector.fetch_offers(keyword, page)
                    for o in offers:
                        candidates.setdefault(o.external_id, (o, category.id))
                    if not has_next:
                        break
            except Exception as exc:  # one bad keyword (e.g. rate limit) must not stop the rest
                failed.append((keyword, exc))
    saved = _save_best(db, connector.program, candidates, keep)
    if failed:
        names = ", ".join(k for k, _ in failed)
        raise RuntimeError(f"{len(failed)} of {total} keywords failed: {names} (first error: {failed[0][1]})")
    return saved


def _save_best(db: Db, program: str, candidates: dict[str, tuple[Offer, str]], keep: int) -> int:
    ranked = sorted(((offer_score(o), o, n) for o, n in candidates.values()), key=lambda t: -(t[0] or -1))
    ranked = [t for t in ranked if t[0] is not None]
    top = ranked[:READ_TOP]
    stored = catalog.get_products(db, [catalog.product_id(program, o.external_id) for _, o, _ in top])
    pinned = {s.id for s in db.col("products").where(filter=FieldFilter("pinned", "==", True)).select([]).stream()}
    chosen = []
    for _, o, category_id in top:  # the best, skipping products the person excluded
        existing = stored.get(catalog.product_id(program, o.external_id))
        if len(chosen) < keep and not (existing and existing.excluded):
            chosen.append((o, category_id, existing))
    count = len(chosen)
    taken = {o.external_id for o, _, _ in chosen}
    for _, o, category_id in ranked:  # pinned products are refreshed wherever they rank
        pid = catalog.product_id(program, o.external_id)
        if pid in pinned and o.external_id not in taken:
            chosen.append((o, category_id, stored.get(pid) or catalog.get_product(db, pid)))
    for o, category_id, existing in chosen:
        catalog.save_product(db, _merge(program, o, category_id, existing))
    return count


def _merge(program: str, o: Offer, category_id: str, existing: Product | None) -> Product:
    now = now_utc()
    p = existing or Product(id=catalog.product_id(program, o.external_id), program=program,
                            external_id=o.external_id, title=o.title, url=o.url, category_id=category_id)
    p.title, p.url, p.image_url = o.title, o.url, o.image_url
    p.price, p.rating, p.sales, p.shop_name = o.price, o.rating, o.sales, o.shop_name
    p.commission_rate = Decimal(o.commission_rate)
    p.extra_commission_rate = Decimal(o.extra_commission_rate)
    p.discount_rate, p.shop_type, p.period_end = o.discount_rate, list(o.shop_type), o.period_end
    p.category_ids, p.shop_id, p.price_max = list(o.category_ids), o.shop_id or None, o.price_max
    p.shopee_commission_rate = Decimal(o.shopee_commission_rate)
    p.seen_at = p.updated_at = now
    p.score = product_score(p)
    return p
