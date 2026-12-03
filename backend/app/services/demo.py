"""Test-mode data, deleted in one go so it never mixes with real data (Ajustes → Modo de teste).

Test-mode data is already marked: sample products and everything made from them have program "fixture", and
posts that were only simulated have an external_post_id starting with "dry-run-". A draft goes only when none of
its posts is real: a link handed out by hand ("manual") or a real post keeps it, with its files.
"""

import shutil

from google.cloud.firestore_v1.base_query import FieldFilter

from app.services import bio
from app.services.media import media_root
from app.store import Db, jobs
from app.store.records import Post, load

SAMPLE = "fixture"
SIMULATED = "dry-run-"


def _demo_post(p: Post) -> bool:
    return p.program == SAMPLE or (p.external_post_id or "").startswith(SIMULATED)


def _delete(db: Db, collection: str, ids: list[str]) -> None:
    for start in range(0, len(ids), jobs.BATCH):
        batch = db.client.batch()
        for doc_id in ids[start:start + jobs.BATCH]:
            batch.delete(db.col(collection).document(doc_id))
        batch.commit()


def clear(db: Db) -> dict[str, int]:
    """Delete the person's test-mode data and return how many of each went."""
    by_draft: dict[str, list[Post]] = {}
    for snap in db.col("posts").stream():
        p = load(Post, snap)
        by_draft.setdefault(p.draft_id, []).append(p)
    gone_posts = [p for ps in by_draft.values() for p in ps if _demo_post(p)]
    products = [s.id for s in db.col("products").where(filter=FieldFilter("program", "==", SAMPLE)).stream()]
    gone_drafts = [
        s.id for s in db.col("drafts").stream()
        if ((s.to_dict() or {}).get("product_id") or "").startswith(f"{SAMPLE}_")
        or (by_draft.get(s.id) and all(_demo_post(p) for p in by_draft[s.id]))
    ]
    conversions = [s.id for s in db.col("conversions").where(filter=FieldFilter("program", "==", SAMPLE)).stream()]

    _delete(db, "posts", [str(p.number) for p in gone_posts])
    _delete(db, "drafts", gone_drafts)
    _delete(db, "products", products)
    _delete(db, "conversions", conversions)
    for draft_id in gone_drafts:
        shutil.rmtree(media_root(db.uid) / draft_id, ignore_errors=True)
    if gone_posts:  # the link page lists posts: rebuild its list from what's left
        bio.items_path(db.uid).unlink(missing_ok=True)
        bio.refresh(db)
    return {"products": len(products), "drafts": len(gone_drafts), "posts": len(gone_posts),
            "conversions": len(conversions)}
