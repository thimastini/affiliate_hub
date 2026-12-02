"""Niches and products. Product IDs are "<program>_<external_id>", so re-imports update in place."""

import time
from datetime import datetime

from google.cloud import firestore
from google.cloud.firestore_v1.base_query import FieldFilter

from app.store.base import Db, encode, index, valid_id
from app.store.records import Niche, Product, dump, load

SORTS = {  # the hub's sort options: (field, direction)
    "score": ("score", firestore.Query.DESCENDING),
    # Prices are stored exactly ({"$dec": "9.90"}), which sorts as text; this numeric copy sorts right.
    "price": ("price_num", firestore.Query.ASCENDING),
    "sales": ("sales", firestore.Query.DESCENDING),
    "updated": ("updated_at", firestore.Query.DESCENDING),
}
for _field, _dir in SORTS.values():
    index("products", ("niche_id", "ASCENDING"), (_field, _dir))
UNPRICED = 1e12  # sorts after every real price
SEARCH_WINDOW = 300  # shortcut: text search scans the newest 300 products (Firestore has no "contains")
SEARCH_CACHE_SECONDS = 60  # typing several searches in a row reads the window once
_searched: dict[tuple[str, str | None], tuple[float, list[Product]]] = {}  # (uid, niche) -> (until, window)


def product_id(program: str, external_id: str) -> str:
    return f"{program}_{external_id}"


def niches(db: Db, enabled_only: bool = False) -> list[Niche]:
    found = [load(Niche, s) for s in db.col("niches").stream()]
    found.sort(key=lambda n: (n.name.lower(), n.id))
    return [n for n in found if n.enabled] if enabled_only else found


def get_niche(db: Db, niche_id: str) -> Niche | None:
    if not valid_id(niche_id):
        return None
    snap = db.col("niches").document(niche_id).get()
    return load(Niche, snap) if snap.exists else None


def save_niches(db: Db, wanted: list[Niche]) -> None:
    """Replace the person's niches with `wanted` (new ones get an ID)."""
    col = db.col("niches")
    keep = set()
    batch = db.client.batch()
    for n in wanted:
        ref = col.document(n.id) if n.id else col.document()
        n.id = ref.id
        keep.add(ref.id)
        batch.set(ref, dump(n))
    for ref in col.list_documents():
        if ref.id not in keep:
            batch.delete(ref)
    batch.commit()


def get_product(db: Db, pid: str) -> Product | None:
    if not valid_id(pid):
        return None
    snap = db.col("products").document(pid).get()
    return load(Product, snap) if snap.exists else None


def get_products(db: Db, ids: list[str]) -> dict[str, Product]:
    """Several products in one round trip (one read each)."""
    refs = [db.col("products").document(i) for i in dict.fromkeys(ids)]
    return {s.id: load(Product, s) for s in db.client.get_all(refs) if s.exists}


def save_product(db: Db, p: Product) -> None:
    body = dump(p) | {"price_num": float(p.price) if p.price is not None else UNPRICED}
    db.col("products").document(p.id).set(body)
    for key in [k for k in list(_searched) if k[0] == db.uid]:  # a search right after shows the change
        _searched.pop(key, None)


def list_products(db: Db, niche_id: str | None = None, q: str | None = None, sort: str = "score",
                  limit: int = 100) -> tuple[int, list[Product]]:
    """(total, page) for the hub's product list."""
    if q:
        needle = q.strip().lower()
        found = [p for p in _search_window(db, niche_id) if needle in p.title.lower()]
        field, direction = SORTS.get(sort, SORTS["score"])
        field = "price" if field == "price_num" else field
        found.sort(key=lambda p: (getattr(p, field) is None, getattr(p, field) or 0),
                   reverse=direction == firestore.Query.DESCENDING)
        return len(found), found[:limit]
    query = _in_niche(db, niche_id)
    total = query.count().get()[0][0].value
    field, direction = SORTS.get(sort, SORTS["score"])
    rows = query.order_by(field, direction=direction).limit(limit).stream()
    return int(total), [load(Product, s) for s in rows]


def _in_niche(db: Db, niche_id: str | None):
    query = db.col("products")
    return query.where(filter=FieldFilter("niche_id", "==", niche_id)) if niche_id else query


def _search_window(db: Db, niche_id: str | None) -> list[Product]:
    hit = _searched.get((db.uid, niche_id))
    if hit and hit[0] > time.monotonic():
        return hit[1]
    recent = _in_niche(db, niche_id).order_by("updated_at", direction=firestore.Query.DESCENDING).limit(SEARCH_WINDOW)
    window = [load(Product, s) for s in recent.stream()]
    _searched[(db.uid, niche_id)] = (time.monotonic() + SEARCH_CACHE_SECONDS, window)
    return window


def updated_since(db: Db, since: datetime) -> dict[str, Product]:
    query = db.col("products").where(filter=FieldFilter("updated_at", ">=", encode(since)))
    return {p.id: p for p in (load(Product, s) for s in query.stream())}


def best_unposted(db: Db, niche_id: str, exclude_ids: set[str], limit: int) -> list[Product]:
    """The niche's best-scored products, skipping excluded ones and those in `exclude_ids`."""
    rows = (db.col("products").where(filter=FieldFilter("niche_id", "==", niche_id))
            .order_by("score", direction=firestore.Query.DESCENDING).limit(limit + len(exclude_ids) + 20).stream())
    out = []
    for p in (load(Product, s) for s in rows):
        if p.score is None or p.excluded or p.id in exclude_ids:
            continue
        out.append(p)
        if len(out) == limit:
            break
    return out
