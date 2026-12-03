"""The one-time copy of Firestore's data into SQLite, at the first start after the switch.

It runs only when IMPORT_FROM_FIRESTORE is on and it hasn't run before (a marker row records it, so a deleted
account is never brought back). It is one transaction: if
anything fails (Firestore's quota, a count that doesn't match), nothing is kept and startup fails, so the
deploy's health check fails and the server goes back to the previous version.
"""

import logging
from datetime import UTC, datetime

from app.config import Settings
from app.store import docs

log = logging.getLogger(__name__)


def _marker(target: docs.Client) -> docs.DocumentReference:
    return target.collection("meta").document("firestore_import")


def _firestore():
    from google.cloud import firestore  # only here: the app itself never talks to Firestore

    return firestore.Client()


def copy(source, target: docs.Client) -> dict[str, int]:
    """Copy every document, keeping ids; return how many went into each table."""
    counts: dict[str, int] = {}

    def put(ref: docs.DocumentReference, table: str, data: dict) -> None:
        ref.set(data)
        counts[table] = counts.get(table, 0) + 1

    with target._atomic() as conn:
        for col in source.collections():
            if col.id != "users":
                for snap in col.stream():
                    put(target.collection(col.id).document(snap.id), col.id, snap.to_dict())
        users = target.collection("users")
        for ref in source.collection("users").list_documents():
            snap = ref.get()
            if snap.exists:  # a person whose data is only in subcollections has no user doc
                put(users.document(ref.id), "users", snap.to_dict())
            for col in ref.collections():
                for s in col.stream():
                    put(users.document(ref.id).collection(col.id).document(s.id), col.id, s.to_dict())
        for table, n in counts.items():
            stored = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
            if stored != n:
                raise RuntimeError(f"{table}: {n} documents read but {stored} stored")
        _marker(target).set({"at": datetime.now(UTC), "counts": counts})
    return counts


def import_if_empty(target: docs.Client, settings: Settings) -> None:
    if not settings.import_from_firestore or _marker(target).get().exists:
        return
    counts = copy(_firestore(), target)
    log.info("Copied from Firestore: %s", ", ".join(f"{t} {n}" for t, n in sorted(counts.items())) or "nothing")
