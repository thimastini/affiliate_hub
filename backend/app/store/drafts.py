"""Drafts and the AI call log."""

from datetime import UTC, datetime

from app.store import docs
from app.store.docs import FieldFilter

from app import joblog
from app.store.base import Db, encode, index, valid_id
from app.store.records import Draft, LlmCall, dump, load

LIVE = ["pending", "approved", "published"]  # a product with one of these recently isn't drafted again
index("drafts", ("status", "ASCENDING"), ("created_at", "DESCENDING"))
index("drafts", ("status", "ASCENDING"), ("created_at", "ASCENDING"))
index("drafts", ("status", "ASCENDING"), ("scheduled_for", "ASCENDING"))
index("drafts", ("status", "ASCENDING"), ("shared", "ASCENDING"), ("created_at", "ASCENDING"))  # cleanup
index("llmCalls", ("pool", "ASCENDING"), ("billed", "ASCENDING"), ("created_at", "ASCENDING"))
# The AI alert: counts over a created_at range, and the newest fallback.
index("llmCalls", ("pool", "ASCENDING"), ("created_at", "ASCENDING"))
index("llmCalls", ("pool", "ASCENDING"), ("created_at", "DESCENDING"))
index("llmCalls", ("pool", "ASCENDING"), ("ok", "ASCENDING"), ("created_at", "ASCENDING"))
LIST_LIMIT = 50  # each listed draft also reads its product


def get(db: Db, draft_id: str) -> Draft | None:
    if not valid_id(draft_id):
        return None
    snap = db.col("drafts").document(draft_id).get()
    return load(Draft, snap) if snap.exists else None


def save(db: Db, d: Draft) -> Draft:
    ref = db.col("drafts").document(d.id) if d.id else db.col("drafts").document()
    d.id = ref.id
    ref.set(dump(d))
    joblog.changed()
    return d


def update(db: Db, d: Draft, *names: str) -> Draft:
    """Write only these fields: a long-running job never undoes a change made meanwhile (status, media, AI cost)."""
    body = dump(d)
    db.col("drafts").document(d.id).update({n: body[n] for n in names})
    joblog.changed()
    return d


def delete(db: Db, draft_id: str) -> None:
    db.col("drafts").document(draft_id).delete()


def _status(status: str):
    return FieldFilter("status", "==", status)


def list_drafts(db: Db, status: str | None) -> list[Draft]:
    """Up to 50 drafts, scheduled ones first (soonest first), then the newest."""
    query = db.col("drafts")
    if status:
        query = query.where(filter=_status(status))
    rows = [load(Draft, s) for s in query.order_by("created_at", direction=docs.Query.DESCENDING)
            .limit(LIST_LIMIT).stream()]
    scheduled = sorted((d for d in rows if d.scheduled_for), key=lambda d: d.scheduled_for)
    return scheduled + [d for d in rows if not d.scheduled_for]


def with_status(db: Db, status: str) -> list[Draft]:
    return [load(Draft, s) for s in db.col("drafts").where(filter=_status(status)).stream()]


def count(db: Db, status: str) -> int:
    return int(db.col("drafts").where(filter=_status(status)).count().get()[0][0].value)


def counts(db: Db) -> dict[str, int]:
    out = {}
    for status in ("pending", "approved", "rejected", "published", "expired", "failed"):
        n = count(db, status)
        if n:
            out[status] = n
    return out


def due(db: Db, now: datetime, limit: int | None = None) -> list[Draft]:
    query = (db.col("drafts").where(filter=_status("approved"))
             .where(filter=FieldFilter("scheduled_for", "<=", encode(now))).order_by("scheduled_for"))
    if limit:
        query = query.limit(limit)
    return [load(Draft, s) for s in query.stream()]


def next_scheduled(db: Db) -> datetime | None:
    """When the next approved draft goes out (approving gives each one a slot)."""
    # The range filter leaves out a stored null, which order_by alone would sort first.
    query = (db.col("drafts").where(filter=_status("approved"))
             .where(filter=FieldFilter("scheduled_for", ">", encode(datetime(2000, 1, 1, tzinfo=UTC))))
             .order_by("scheduled_for").limit(1))
    return next((load(Draft, s).scheduled_for for s in query.stream()), None)


def older_than(db: Db, status: str, before: datetime, unshared_only: bool = False) -> list[Draft]:
    query = db.col("drafts").where(filter=_status(status))
    if unshared_only:
        query = query.where(filter=FieldFilter("shared", "==", False))
    query = query.where(filter=FieldFilter("created_at", "<", encode(before))).order_by("created_at")
    return [load(Draft, s) for s in query.stream()]


def with_old_media(db: Db) -> list[Draft]:
    """Drafts that may lose their files: no longer waiting to go out, files still there."""
    query = db.col("drafts").where(filter=FieldFilter("status", "in", ["published", "rejected", "expired"]))
    return [d for d in (load(Draft, s) for s in query.stream()) if d.media and not d.media_removed_at]


def recent_product_ids(db: Db, since: datetime) -> set[str]:
    query = (db.col("drafts").where(filter=FieldFilter("status", "in", LIVE))
             .where(filter=FieldFilter("created_at", ">=", encode(since))))
    return {s.get("product_id") for s in query.select(["product_id"]).stream()}


def waiting_product_ids(db: Db) -> set[str]:
    """Products with a draft still waiting to go out (pending or approved), however old."""
    query = db.col("drafts").where(filter=FieldFilter("status", "in", ["pending", "approved"]))
    return {s.get("product_id") for s in query.select(["product_id"]).stream()}


def waiting_drafts(db: Db) -> dict[str, dict]:
    """Each product's draft still waiting to go out (pending or approved): {"id", "status"}, for linking to it."""
    query = db.col("drafts").where(filter=FieldFilter("status", "in", ["pending", "approved"]))
    return {s.get("product_id"): {"id": s.id, "status": s.get("status")} for s in query.stream()}


def open_product_ids(db: Db) -> set[str]:
    """Products whose draft still needs them: waiting, scheduled, or failed and up for another try."""
    query = db.col("drafts").where(filter=FieldFilter("status", "in", ["pending", "approved", "failed"]))
    return {s.get("product_id") for s in query.select(["product_id"]).stream()}


def created_since(db: Db, since: datetime) -> int:
    query = db.col("drafts").where(filter=FieldFilter("created_at", ">=", encode(since)))
    return int(query.count().get()[0][0].value)


def log_llm_call(db: Db, call: LlmCall) -> None:
    ref = db.col("llmCalls").document()
    call.id = ref.id
    ref.set(dump(call))
    if call.draft_id and call.cost and call.cost > 0:
        db.col("drafts").document(call.draft_id).update({"ai_cost": docs.Increment(call.cost)})


def llm_calls(db: Db, limit: int = 20, since: datetime | None = None) -> list[LlmCall]:
    query = db.col("llmCalls")
    if since:
        query = query.where(filter=FieldFilter("created_at", ">", encode(since)))
    query = query.order_by("created_at", direction=docs.Query.DESCENDING).limit(limit)
    return [load(LlmCall, s) for s in query.stream()]


def alert_counts(db: Db, since: datetime | None, count_paid: bool) -> dict:
    """Template fallbacks (and paid copy, when free models should write) since the last ack.

    Count queries cost one read per 1,000 calls, so the always-visible banner stays cheap.
    """
    def calls(*filters):
        query = db.col("llmCalls")
        for f in filters + ((FieldFilter("created_at", ">", encode(since)),) if since else ()):
            query = query.where(filter=f)
        return query

    template = calls(FieldFilter("pool", "==", "template"))
    paid = calls(FieldFilter("pool", "==", "paid"), FieldFilter("ok", "==", True))
    latest = list(template.order_by("created_at", direction=docs.Query.DESCENDING).limit(1).stream())
    return {
        "template": int(template.count().get()[0][0].value),
        "paid": int(paid.count().get()[0][0].value) if count_paid else 0,
        "last_error": latest[0].get("error") if latest else None,  # fallbacks carry what went wrong
    }


def paid_calls_since(db: Db, since: datetime) -> int:
    """Billed paid calls since `since` (the paid daily cap)."""
    query = (db.col("llmCalls").where(filter=FieldFilter("pool", "==", "paid"))
             .where(filter=FieldFilter("billed", "==", True))
             .where(filter=FieldFilter("created_at", ">=", encode(since))))
    return int(query.count().get()[0][0].value)
