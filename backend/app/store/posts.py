"""Posts (one per channel per draft) and the commissions they earned."""

from datetime import datetime

from app.store.docs import NotFound
from app.store import docs
from app.store.docs import FieldFilter

from app import joblog
from app.store.base import Db, encode, index
from app.store.records import Conversion, Post, dump, load

index("posts", ("channel", "ASCENDING"), ("published_at", "DESCENDING"))


def create(db: Db, post: Post) -> Post:
    post.number = db.next_post_number()
    db.col("posts").document(str(post.number)).set(dump(post))
    joblog.changed()
    try:
        db.col("drafts").document(post.draft_id).update({"shared": True})
    except NotFound:
        pass  # a post without a stored draft (tests, or a draft already cleaned up)
    return post


def last_published(db: Db) -> dict[str, datetime]:
    """When each product last really went out (by the bot or copied by hand); simulated posts don't count."""
    out: dict[str, datetime] = {}
    for p in (load(Post, s) for s in db.col("posts").stream()):
        if p.product_id and p.external_post_id and not p.external_post_id.startswith("dry-run-"):
            out[p.product_id] = max(out.get(p.product_id, p.published_at), p.published_at)
    return out


def product_ids_since(db: Db, since: datetime) -> set[str]:
    """Products posted since then, by the bot or copied by hand."""
    query = db.col("posts").where(filter=FieldFilter("published_at", ">=", encode(since)))
    return {s.get("product_id") for s in query.select(["product_id"]).stream()}


def count_since(db: Db, since: datetime) -> int:
    """Posts since then. The link page's cards ("page", services/links.page_card) aren't posts of their own."""
    query = db.col("posts").where(filter=FieldFilter("published_at", ">=", encode(since)))
    cards = query.where(filter=FieldFilter("channel", "==", "page"))
    return int(query.count().get()[0][0].value) - int(cards.count().get()[0][0].value)


def published_between(db: Db, since: datetime, until: datetime) -> list[Post]:
    """Posts published in [since, until)."""
    query = (db.col("posts").where(filter=FieldFilter("published_at", ">=", encode(since)))
             .where(filter=FieldFilter("published_at", "<", encode(until))))
    return [load(Post, s) for s in query.stream()]


def update(db: Db, post: Post) -> None:
    db.col("posts").document(str(post.number)).set(dump(post))


def delete(db: Db, number: int) -> None:
    db.col("posts").document(str(number)).delete()


def get(db: Db, number: int) -> Post | None:
    snap = db.col("posts").document(str(number)).get()
    return load(Post, snap) if snap.exists else None


def for_draft(db: Db, draft_id: str, channel: str | None = None) -> list[Post]:
    query = db.col("posts").where(filter=FieldFilter("draft_id", "==", draft_id))
    if channel:
        query = query.where(filter=FieldFilter("channel", "==", channel))
    return sorted((load(Post, s) for s in query.stream()), key=lambda p: p.number)


def newest_by_draft(db: Db, draft_ids: list[str]) -> dict[str, datetime]:
    """Each draft's newest post time, by the bot or copied by hand; drafts without posts are left out."""
    newest: dict[str, datetime] = {}
    for start in range(0, len(draft_ids), 30):  # Firestore's limit for "in"
        query = db.col("posts").where(filter=FieldFilter("draft_id", "in", draft_ids[start:start + 30]))
        for p in (load(Post, s) for s in query.stream()):
            if p.draft_id not in newest or p.published_at > newest[p.draft_id]:
                newest[p.draft_id] = p.published_at
    return newest


def recent(db: Db, channels: list[str] | None, limit: int) -> list[Post]:
    query = db.col("posts")
    if channels:
        query = query.where(filter=FieldFilter("channel", "in", channels))
    query = query.order_by("published_at", direction=docs.Query.DESCENDING).limit(limit)
    return [load(Post, s) for s in query.stream()]


def by_sub_ids(db: Db, sub_ids: list[str]) -> dict[str, Post]:
    wanted = [s for s in dict.fromkeys(sub_ids) if s]
    out = {}
    for i in range(0, len(wanted), 30):  # Firestore "in" takes up to 30 values
        query = db.col("posts").where(filter=FieldFilter("sub_id", "in", wanted[i:i + 30]))
        out.update({p.sub_id: p for p in (load(Post, s) for s in query.stream())})
    return out


def _conversion_id(c: Conversion) -> str:
    return f"{c.program}_{c.external_order_id}_{c.sub_id or 'none'}".replace("/", "_")


def save_conversion(db: Db, c: Conversion) -> bool:
    """Insert or update by (program, order, sub-ID). True when it's new."""
    ref = db.col("conversions").document(_conversion_id(c))
    new = not ref.get().exists
    c.id = ref.id
    ref.set(dump(c))
    return new


def save_conversions(db: Db, items: list[Conversion]) -> None:
    """Insert or update many by (program, order, sub-ID) without reading them first (batches of 400)."""
    for start in range(0, len(items), 400):
        batch = db.client.batch()
        for c in items[start:start + 400]:
            ref = db.col("conversions").document(_conversion_id(c))
            c.id = ref.id
            batch.set(ref, dump(c))
        batch.commit()


def conversions_for(db: Db, sub_ids: list[str]) -> list[Conversion]:
    wanted = [s for s in dict.fromkeys(sub_ids) if s]
    out = []
    for i in range(0, len(wanted), 30):  # Firestore "in" takes up to 30 values
        query = db.col("conversions").where(filter=FieldFilter("sub_id", "in", wanted[i:i + 30]))
        out += [load(Conversion, s) for s in query.stream()]
    return out


def conversions_between(db: Db, start: datetime, end: datetime) -> list[Conversion]:
    query = (db.col("conversions").where(filter=FieldFilter("ordered_at", ">=", encode(start)))
             .where(filter=FieldFilter("ordered_at", "<", encode(end))).order_by("ordered_at"))
    return [load(Conversion, s) for s in query.stream()]
