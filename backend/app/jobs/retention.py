"""Daily cleanup: storage on the free tier stays small and the person's history stays readable."""

import shutil
from datetime import datetime, timedelta

from app.services.media import media_root
from app.store import Db, drafts, jobs, posts

DRAFTS_KEPT = timedelta(days=90)
LOGS_KEPT = timedelta(days=30)


def cleanup(db: Db, now: datetime) -> int:
    """Delete rejected/expired drafts older than 90 days (and their files) and logs older than 30; return docs deleted."""
    old = [d for status in ("rejected", "expired") for d in drafts.older_than(db, status, now - DRAFTS_KEPT)]
    # A draft whose link was handed out stays, with its posts: "Publicados" never loses an entry.
    gone = [d for d in old if not posts.for_draft(db, d.id)]
    for start in range(0, len(gone), jobs.BATCH):
        batch = db.client.batch()
        for d in gone[start:start + jobs.BATCH]:
            batch.delete(db.col("drafts").document(d.id))
        batch.commit()
    for d in gone:
        shutil.rmtree(media_root(db.uid) / d.id, ignore_errors=True)
    return (len(gone) + jobs.delete_older(db, "jobRuns", "started_at", now - LOGS_KEPT)
            + jobs.delete_older(db, "llmCalls", "created_at", now - LOGS_KEPT))
