"""Move every account from niches to Shopee categories, once. Safe to run again.

Run inside the app container, after refresh_categories has filled the shared list:
    python -m scripts.migrate_niches --dry-run   (prints what would change, changes nothing)
    python -m scripts.migrate_niches
"""

import argparse
import json
import unicodedata
from collections import Counter
from collections.abc import Callable
from pathlib import Path

from google.cloud import firestore

from app.config import get_settings
from app.services import bio
from app.store import Db, categories
from app.store.records import Category

# The 16 niches new accounts used to start with, by Shopee's top-level id (from the live shopeeOfferV2 list).
DEFAULT_MAP = {
    "Acessórios de Moda": "100009",
    "Eletrodomésticos": "100010",
    "Celulares e Dispositivos": "100013",
    "Viagens e Bagagens": "100015",
    "Relógios": "100534",
    "Animais Domésticos": "100631",
    "Jogos e Consoles": "100634",
    "Câmeras e Drones": "100635",
    "Casa e Decoração": "100636",
    "Esportes e Atividades ao Ar Livre": "100637",
    "Papelaria": "100638",
    "Hobbies e Coleções": "100639",
    "Computadores e Acessórios": "100644",
    "Peças e Acessórios para Veículos": "100640",
    "Saúde": "100001",
    "Beleza": "100630",
}


def _fold(name: str) -> str:
    return unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower().strip()


def _by_keywords(connector, keywords: list[str], l1s: set[str]) -> str | None:
    """The top-level category most of the keywords' first-page results fall into; None on a tie or no results."""
    if connector is None:
        return None
    votes = Counter(str(o.category_ids[0]) for kw in keywords for o in connector.fetch_offers(kw, 1)[0]
                    if o.category_ids and str(o.category_ids[0]) in l1s)
    top = votes.most_common(2)
    if not top or (len(top) == 2 and top[0][1] == top[1][1]):
        return None
    return top[0][0]


def _commit(client: firestore.Client, writes: list) -> None:
    for start in range(0, len(writes), 400):  # a batch holds at most 500 writes
        batch = client.batch()
        for ref, fields in writes[start:start + 400]:
            batch.update(ref, fields)
        batch.commit()


def migrate(client: firestore.Client, uid: str, connector_for: Callable, dry_run: bool) -> dict:
    db = Db(client, uid)
    shared = categories.shared(client)
    l1s = {cid for cid, c in shared.items() if c.level == 1}
    by_name = {_fold(c.name_pt): cid for cid, c in shared.items() if c.level == 1 and c.name_pt}
    niches = [{"id": s.id, **s.to_dict()} for s in db.col("niches").stream()]

    def l1_for_name(name: str) -> str | None:
        found = DEFAULT_MAP.get(name) or by_name.get(_fold(name))
        return found if found in l1s else None

    mapping: dict[str, str] = {}  # niche id -> category id
    skipped = []
    connector = None
    for n in niches:
        cid = l1_for_name(n.get("name", ""))
        if cid is None:
            connector = connector or connector_for(uid)
            cid = _by_keywords(connector, n.get("keywords") or [], l1s)
        if cid is None:
            skipped.append(n.get("name", n["id"]))
        else:
            mapping[n["id"]] = cid

    # Several niches on one category: keywords merged, on if any was on, the first mood kept.
    merged = {c.id: c for c in categories.of(db)}
    for n in niches:
        cid = mapping.get(n["id"])
        if cid is None:
            continue
        if cid not in merged:
            c = merged[cid] = Category(id=cid, enabled=bool(n.get("enabled", True)), mood=n.get("mood"))
        else:
            c = merged[cid]
            c.enabled = c.enabled or bool(n.get("enabled", True))
            c.mood = c.mood or n.get("mood")
        c.keywords += [k for k in n.get("keywords") or [] if k not in c.keywords]

    names = {n.get("name", ""): shared[mapping[n["id"]]].name_pt for n in niches if n["id"] in mapping}

    def new_label(old: str) -> str | None:
        """A niche name becomes its category's name. A name nothing maps (a niche deleted long ago) stays as the
        label once every niche is mapped; until then None: leave it, a later run may still map it."""
        if not old or old in names:
            return names.get(old, old)
        cid = l1_for_name(old)
        return shared[cid].name_pt if cid else None if skipped else old

    writes = []
    for snap in db.col("products").stream():
        old = (snap.to_dict() or {}).get("niche_id")
        if old in mapping:
            writes.append((snap.reference, {"category_id": mapping[old], "niche_id": firestore.DELETE_FIELD}))
    products = len(writes)
    counts = {}
    for col in ("posts", "conversions"):
        before = len(writes)
        for snap in db.col(col).stream():
            data = snap.to_dict() or {}
            if "niche" in data and (label := new_label(data["niche"])) is not None:
                writes.append((snap.reference, {"category": label, "niche": firestore.DELETE_FIELD}))
        counts[col] = len(writes) - before

    path = bio.items_path(uid)
    cards = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"items": []}
    renamed = [i for i in cards["items"] if "niche" in i and new_label(i["niche"]) is not None]

    summary = {"uid": uid, "dry_run": dry_run, "categories": names, "skipped": skipped, "products": products,
               "posts": counts["posts"], "conversions": counts["conversions"], "bio_cards": len(renamed),
               "niches_deleted": bool(niches) and not skipped}
    if dry_run:
        return summary

    if mapping:
        categories.save(db, sorted(merged.values(), key=lambda c: c.id))
    _commit(client, writes)
    if renamed:
        def rename(data: dict) -> None:  # read again here: a post may have added a card meanwhile
            for i in data["items"]:
                if "niche" in i and (label := new_label(i["niche"])) is not None:
                    del i["niche"]
                    i["category"] = label or ""

        bio._edit(db, rename)  # the list's own read-change-write, written atomically
        bio.refresh(db)
    done = [n for n in niches if n["id"] in mapping]  # the skipped ones stay for a later run
    if done:
        backup = Path(get_settings().data_dir) / "migrations" / f"niches-{uid}.json"
        backup.parent.mkdir(parents=True, exist_ok=True)
        earlier = json.loads(backup.read_text(encoding="utf-8")) if backup.is_file() else []
        kept = {n["id"]: n for n in [*earlier, *done]}
        backup.write_text(json.dumps(list(kept.values()), ensure_ascii=False, indent=2), encoding="utf-8")
        batch = client.batch()
        for n in done:
            batch.delete(db.col("niches").document(n["id"]))
        batch.commit()
    return summary


def main() -> None:
    from app.auth import get_firestore
    from app.connectors.fixture import FixtureConnector
    from app.connectors.registry import get_connector
    from app.store.users import all_uids

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="print what would change, change nothing")
    args = parser.parse_args()
    client, settings = get_firestore(), get_settings()

    def connector_for(uid: str):
        found = get_connector(settings, Db(client, uid))
        return None if isinstance(found, FixtureConnector) else found  # sample products say nothing about categories

    for uid in all_uids(client):
        try:
            summary = migrate(client, uid, connector_for, args.dry_run)
        except Exception as exc:  # one account's failure (e.g. Shopee refusing its keys) doesn't stop the rest
            summary = {"uid": uid, "error": str(exc)}
        print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
