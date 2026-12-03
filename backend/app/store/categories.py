"""Shopee's categories: the list shared by everyone, and the ones each person posts about."""

import json
from pathlib import Path

from google.cloud import firestore

from app.store.base import Db, valid_id
from app.store.records import Category, ShopeeCategory, dump, load

SHARED = "shopee_categories"  # top level, outside every account; only the server writes it
SEED = Path(__file__).resolve().parents[1] / "data" / "shopee_categories_seed.json"
# New accounts start with these on: Casa e Decoração, Beleza, Pets, Mãe e Bebê, Esportes.
DEFAULTS = ("100636", "100630", "100631", "100632", "100637")


def shared(client: firestore.Client) -> dict[str, ShopeeCategory]:
    """Every category Shopee has or had (gone ones included), by id."""
    return {s.id: load(ShopeeCategory, s) for s in client.collection(SHARED).stream()}


_shared = shared  # for of(), whose parameter has the same name


def save_shared(client: firestore.Client, cats: list[ShopeeCategory]) -> None:
    col = client.collection(SHARED)
    for start in range(0, len(cats), 400):  # a batch holds at most 500 writes
        batch = client.batch()
        for c in cats[start:start + 400]:
            batch.set(col.document(c.id), dump(c))
        batch.commit()


def seed_shared_if_empty(client: firestore.Client) -> None:
    """Shopee's 30 top-level categories (and a few subcategories) with Portuguese names, until the first refresh."""
    if next(iter(client.collection(SHARED).limit(1).stream()), None) is not None:
        return
    save_shared(client, [ShopeeCategory(**row) for row in json.loads(SEED.read_text(encoding="utf-8"))])


def name(client: firestore.Client, cat_id: str | None) -> str:
    if not cat_id or not valid_id(cat_id):
        return ""
    snap = client.collection(SHARED).document(cat_id).get()
    return load(ShopeeCategory, snap).name_pt if snap.exists else ""


def of(db: Db, enabled_only: bool = False, shared: dict[str, ShopeeCategory] | None = None) -> list[Category]:
    """The person's categories, by name. Pass `shared` if you already read the list."""
    found = [load(Category, s) for s in db.col("categories").stream()]
    names = shared if shared is not None else _shared(db.client) if found else {}
    found.sort(key=lambda c: ((names[c.id].name_pt if c.id in names else c.id).lower(), c.id))
    return [c for c in found if c.enabled] if enabled_only else found


def get(db: Db, cat_id: str | None) -> Category | None:
    if not cat_id or not valid_id(cat_id):
        return None
    snap = db.col("categories").document(cat_id).get()
    return load(Category, snap) if snap.exists else None


def save(db: Db, wanted: list[Category]) -> None:
    """Replace the person's categories with `wanted` (the document id is Shopee's id)."""
    col = db.col("categories")
    batch = db.client.batch()
    for c in wanted:
        batch.set(col.document(c.id), dump(c))
    keep = {c.id for c in wanted}
    for ref in col.list_documents():
        if ref.id not in keep:
            batch.delete(ref)
    batch.commit()
