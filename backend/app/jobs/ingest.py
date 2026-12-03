"""Quality-first product search.

Each enabled category's offers (by category, Top Performing and its keywords) must pass the quality floors, then
they're scored in memory and only the best are saved: about twice the person's drafts per day, so a rejected draft
has a spare. Pinned products are refreshed whenever they show up.
This keeps Firestore writes to a few dozen a day instead of thousands.
"""

import logging
from decimal import Decimal

from google.cloud.firestore_v1.base_query import FieldFilter

from app.connectors.base import Connector, Offer
from app.services import categories as category_list
from app.services.scoring import PINNED_BOOST, score
from app.store import Db, catalog, categories
from app.store.records import Category, Product
from app.store.users import DEFAULT_DRAFTS_PER_DAY, user
from app.timeutil import now_utc

log = logging.getLogger(__name__)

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


FLOOR_RATING = 4.5  # docs/18-product-floors-and-scoring.md
FLOOR_SALES = 50


def passes_floors(o: Offer) -> bool:
    """Rated (Shopee says 0 when unrated), well rated, and sold enough for the rating to mean something."""
    return bool(o.rating) and o.rating >= FLOOR_RATING and (o.sales or 0) >= FLOOR_SALES


def _sources(chosen: list[Category], names: dict[str, str]) -> list[tuple[str, dict, str | None]]:
    """(label, fetch_offers options, the category its results join; None = by Shopee's own category)."""
    out = []
    for c in chosen:  # best sellers per category; a whole category lists only with the seller-commission filter
        for target in c.subcategories or [c.id]:
            out.append((names.get(target) or f"categoria {target}", {"category_id": target, "ams_only": target == c.id},
                        c.id))
    out.append(("Top Performing", {"top": True}, None))
    for c in chosen:
        for keyword in c.keywords:
            out.append((keyword, {"keyword": keyword}, c.id))
            out.append((f"{keyword} (comissão extra)", {"keyword": keyword, "ams_only": True}, c.id))
    return out


def _own_category(o: Offer, chosen: dict[str, Category]) -> str | None:
    """The enabled category a Top Performing product belongs to, if any (and a chosen subcategory, when narrowed)."""
    if not o.category_ids:
        return None
    c = chosen.get(str(o.category_ids[0]))
    if c is None:
        return None
    if c.subcategories and (len(o.category_ids) < 2 or str(o.category_ids[1]) not in c.subcategories):
        return None
    return c.id


def ingest_offers(db: Db, connector: Connector, max_pages: int = 3) -> int:
    """Gather each enabled category's offers from every source and save the best. Returns how many were saved."""
    keep = 2 * int(user(db).get("drafts_per_day") or DEFAULT_DRAFTS_PER_DAY)
    shared = categories.shared(db.client)
    chosen = categories.of(db, enabled_only=True, shared=shared)
    by_id = {c.id: c for c in chosen}
    # external ID → (offer, category ID, passes the floors); the first category wins
    candidates: dict[str, tuple[Offer, str, bool]] = {}
    failed: list[tuple[str, Exception]] = []
    met: set[tuple[str, str]] = set()  # (L1, L2) pairs seen, so new subcategories join the shared list
    sources = _sources(chosen, {cid: c.name_pt for cid, c in shared.items() if c.name_pt})
    log.info("Searching %d sources for %d categories; keeping the best %d products", len(sources), len(chosen), keep)
    for label, options, category_id in sources:
        keyword = options.pop("keyword", None)
        try:
            for page in range(1, max_pages + 1):
                offers, has_next = connector.fetch_offers(keyword, page, **options)
                log.info("%s, page %d: %d offers", label, page, len(offers))
                for o in offers:
                    if len(o.category_ids) > 1 and o.category_ids[0] and o.category_ids[1]:
                        met.add((str(o.category_ids[0]), str(o.category_ids[1])))
                    target = category_id or _own_category(o, by_id)
                    if target:
                        candidates.setdefault(o.external_id, (o, target, passes_floors(o)))
                if not has_next:
                    break
        except Exception as exc:  # one bad source (e.g. rate limit) must not stop the rest
            log.warning("%s failed: %s", label, exc)
            failed.append((label, exc))
    if met:
        category_list.seen_subcategories(db.client, met, now_utc())
    log.info("%d offers found, %d pass the floors", len(candidates), sum(1 for _, _, ok in candidates.values() if ok))
    saved = _save_best(db, connector.program, candidates, keep)
    log.info("Saved the best %d products", saved)
    if failed:
        names = ", ".join(k for k, _ in failed)
        raise RuntimeError(f"{len(failed)} of {len(sources)} searches failed: {names} (first error: {failed[0][1]})")
    return saved


def _save_best(db: Db, program: str, candidates: dict[str, tuple[Offer, str, bool]], keep: int) -> int:
    ranked = sorted(((offer_score(o), o, n, ok) for o, n, ok in candidates.values()), key=lambda t: -(t[0] or -1))
    ranked = [(score, o, n) for score, o, n, ok in ranked if score is not None]  # every offer, for pinned ones
    passing = {o.external_id for o, _, ok in candidates.values() if ok}
    top = [t for t in ranked if t[1].external_id in passing][:READ_TOP]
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
    p.subcategory_id = str(o.category_ids[1]) if len(o.category_ids) > 1 and o.category_ids[1] else p.subcategory_id
    p.discount_rate, p.shop_type, p.period_end = o.discount_rate, list(o.shop_type), o.period_end
    p.category_ids, p.shop_id, p.price_max = list(o.category_ids), o.shop_id or None, o.price_max
    p.shopee_commission_rate = Decimal(o.shopee_commission_rate)
    p.seen_at = p.updated_at = now
    p.score = product_score(p)
    return p
