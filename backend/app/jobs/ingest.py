"""Quality-first product search.

Each enabled category's offers (by category, Top Performing and its keywords) must pass the quality floors, then
they're scored in memory and only the best are saved: about twice the person's drafts per day, so a rejected draft
has a spare. Pinned products are refreshed whenever they show up. Each run replaces the list: products earlier runs
saved go, unless pinned, excluded (so they stay out) or used by a draft that still needs them.
This keeps Firestore writes to a few dozen a day instead of thousands.
"""

import logging
import time
from decimal import Decimal

from google.cloud.firestore_v1.base_query import FieldFilter

from app.connectors.base import Connector, Offer
from app.services import categories as category_list
from app.services.scoring import PINNED_BOOST, score
from app.store import Db, catalog, categories, drafts
from app.store.records import Category, Product
from app.store.users import DEFAULT_DRAFTS_PER_DAY, user
from app.timeutil import now_utc

log = logging.getLogger(__name__)

READ_TOP = 30  # candidates checked against what's stored (excluded, pinned): one read each
RETRY_PAUSE = 30  # seconds before failed searches are tried again: Shopee's error streaks are over by then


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


def ingest_offers(db: Db, connector: Connector, max_pages: int = 3, failed: list[str] | None = None) -> int:
    """Gather each enabled category's offers from every source and save the best. Returns how many were saved.

    A search that fails is tried again at the end, from the page that failed. The names of those that fail twice
    go in `failed`; the run itself fails only when half the searches or more did.
    """
    keep = 2 * int(user(db).get("drafts_per_day") or DEFAULT_DRAFTS_PER_DAY)
    shared = categories.shared(db.client)
    chosen = categories.of(db, enabled_only=True, shared=shared)
    by_id = {c.id: c for c in chosen}
    # external ID → (offer, category ID, passes the floors); the first category wins
    candidates: dict[str, tuple[Offer, str, bool]] = {}
    met: set[tuple[str, str]] = set()  # (L1, L2) pairs seen, so new subcategories join the shared list
    sources = _sources(chosen, {cid: c.name_pt for cid, c in shared.items() if c.name_pt})
    best = _Best(db, connector.program, keep)
    log.info("Searching %d sources for %d categories; keeping the best %d products", len(sources), len(chosen), keep)

    def search(label: str, options: dict, category_id: str | None, first: int) -> tuple[int, Exception] | None:
        """Runs one source from page `first`; on failure, the page it failed on and why."""
        page = first
        try:
            for page in range(first, max_pages + 1):
                offers, has_next = connector.fetch_offers(options.get("keyword"), page,
                                                          **{k: v for k, v in options.items() if k != "keyword"})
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
            return page, exc
        finally:
            best.save(candidates)
        return None

    retry = []
    for label, options, category_id in sources:
        if miss := search(label, options, category_id, 1):
            log.warning("%s, page %d failed%s: %s; trying again at the end", label, miss[0], _tries(miss[1]), miss[1])
            retry.append((label, options, category_id, miss[0]))
    lost: list[tuple[str, Exception]] = []
    if retry:
        log.info("Trying the %d failed searches again in %d s", len(retry), RETRY_PAUSE)
        time.sleep(RETRY_PAUSE)
        for label, options, category_id, page in retry:
            if miss := search(label, options, category_id, page):
                log.warning("%s, page %d failed again%s: %s", label, miss[0], _tries(miss[1]), miss[1])
                lost.append((label, miss[1]))
    if met:
        category_list.seen_subcategories(db.client, met, now_utc())
    log.info("%d offers found, %d pass the floors", len(candidates), sum(1 for _, _, ok in candidates.values() if ok))
    saved = best.save(candidates)
    best.refresh_pinned(candidates)
    log.info("Saved the best %d products", saved)
    if failed is not None:
        failed += [label for label, _ in lost]
    if lost and 2 * len(lost) >= len(sources):
        names = ", ".join(k for k, _ in lost)
        raise RuntimeError(f"{len(lost)} of {len(sources)} searches failed: {names} (first error: {lost[0][1]})")
    if not lost:  # with searches missing, a product that left the top may only have gone unseen
        best.drop_the_rest()
    return saved


def _tries(exc: Exception) -> str:
    tries = getattr(exc, "tries", 1)
    return f" after {tries} tries" if tries > 1 else ""


class _Best:
    """The best offers so far, saved after each search so the products page fills up while the job runs.

    Only newcomers to the top are written. A product this run created and later offers pushed out of the top is
    deleted again; one that was there before stays. The end result is the same as saving once at the end.
    """

    def __init__(self, db: Db, program: str, keep: int):
        self.db, self.program, self.keep = db, program, keep
        self.stored: dict[str, Product | None] = {}  # what the catalog held before this run (None: nothing), read once
        self.saved: set[str] = set()
        self.kept: set[str] = set()  # the current top

    def _top(self, candidates: dict[str, tuple[Offer, str, bool]]) -> list[tuple[str, Offer, str]]:
        """The best `keep` passing offers, skipping excluded products; reads stored ones only as far as needed."""
        ranked = sorted(((offer_score(o), o, n) for o, n, ok in candidates.values() if ok), key=lambda t: -(t[0] or -1))
        ranked = [(catalog.product_id(self.program, o.external_id), o, n) for s, o, n in ranked if s is not None]
        ranked = ranked[:READ_TOP]
        top, i = [], 0
        while len(top) < self.keep and i < len(ranked):
            batch = ranked[i:i + self.keep - len(top)]
            i += len(batch)
            unknown = [pid for pid, _, _ in batch if pid not in self.stored]
            if unknown:
                found = catalog.get_products(self.db, unknown)
                self.stored |= {pid: found.get(pid) for pid in unknown}
            top += [t for t in batch if not (self.stored[t[0]] and self.stored[t[0]].excluded)]
        return top

    def save(self, candidates: dict[str, tuple[Offer, str, bool]]) -> int:
        top = self._top(candidates)
        for pid, o, category_id in top:
            if pid not in self.saved:
                catalog.save_product(self.db, _merge(self.program, o, category_id, self.stored[pid]))
                self.saved.add(pid)
        kept = self.kept = {pid for pid, _, _ in top}
        for pid in [pid for pid in self.saved if pid not in kept and self.stored[pid] is None]:
            catalog.delete_product(self.db, pid)
            self.saved.discard(pid)
        return len(top)

    def drop_the_rest(self) -> None:
        """Delete stored products outside this run's top, except pinned, excluded and those an open draft uses."""
        if not self.kept:
            return  # nothing found: an empty list helps no one
        busy = drafts.open_product_ids(self.db)
        gone = [s.id for s in self.db.col("products").select(["pinned", "excluded"]).stream()
                if s.id not in self.kept and s.id not in busy
                and not (s.to_dict().get("pinned") or s.to_dict().get("excluded"))]
        for pid in gone:
            catalog.delete_product(self.db, pid)
        if gone:
            log.info("Removed %d products from earlier searches", len(gone))

    def refresh_pinned(self, candidates: dict[str, tuple[Offer, str, bool]]) -> None:
        """Pinned products found anywhere (even below the floors) get the offer's fresh details."""
        pinned = {s.id for s in self.db.col("products").where(filter=FieldFilter("pinned", "==", True)).select([]).stream()}
        for o, category_id, _ in candidates.values():
            pid = catalog.product_id(self.program, o.external_id)
            if pid in pinned and pid not in self.saved and offer_score(o) is not None:
                existing = self.stored.get(pid) or catalog.get_product(self.db, pid)
                catalog.save_product(self.db, _merge(self.program, o, category_id, existing))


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
