"""Job status (the last run of each job) and history (only runs that did something or failed)."""

from datetime import datetime

from google.cloud import firestore
from google.cloud.firestore_v1.base_query import FieldFilter

from app.store.base import Db, encode, index
from app.store.records import JobRun, dump, load

index("jobRuns", ("job_name", "ASCENDING"), ("started_at", "DESCENDING"))
BATCH = 400


def record_status(db: Db, run: JobRun) -> None:
    db.col("jobs").document(run.job_name).set(dump(run))


def statuses(db: Db) -> list[JobRun]:
    return [load(JobRun, s) for s in db.col("jobs").stream()]


def add_history(db: Db, run: JobRun) -> JobRun:
    ref = db.col("jobRuns").document(run.id) if run.id else db.col("jobRuns").document()
    run.id = ref.id
    ref.set(dump(run))
    return run


def get_run(db: Db, run_id: str) -> JobRun | None:
    snap = db.col("jobRuns").document(run_id).get()
    return load(JobRun, snap) if snap.exists else None


def history(db: Db, name: str, limit: int) -> list[JobRun]:
    query = (db.col("jobRuns").where(filter=FieldFilter("job_name", "==", name))
             .order_by("started_at", direction=firestore.Query.DESCENDING).limit(limit))
    return [load(JobRun, s) for s in query.stream()]


def delete_older(db: Db, collection: str, field: str, before: datetime) -> int:
    """Delete docs in one of the person's collections whose `field` is older than `before`."""
    deleted = 0
    while True:
        docs = list(db.col(collection).where(filter=FieldFilter(field, "<", encode(before))).limit(BATCH).stream())
        if not docs:
            return deleted
        batch = db.client.batch()
        for snap in docs:
            batch.delete(snap.reference)
        batch.commit()
        deleted += len(docs)
