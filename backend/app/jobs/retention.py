"""Daily cleanup: storage on the free tier stays small and the person's history stays readable."""

import logging
import shutil
from datetime import datetime, timedelta

from app.services.media import media_root
from app.store import Db, drafts, jobs, posts
from app.store.users import delete_old_oauth_states

log = logging.getLogger(__name__)

DRAFTS_KEPT = timedelta(days=90)
LOGS_KEPT = timedelta(days=30)


def cleanup(db: Db, now: datetime) -> int:
    """Delete rejected/expired drafts older than 90 days (and their files) and logs older than 30; return docs deleted."""
    # A draft whose link was handed out stays, with its posts: "Publicados" never loses an entry.
    gone = [d for status in ("rejected", "expired")
            for d in drafts.older_than(db, status, now - DRAFTS_KEPT, unshared_only=True)]
    for start in range(0, len(gone), jobs.BATCH):
        batch = db.client.batch()
        for d in gone[start:start + jobs.BATCH]:
            batch.delete(db.col("drafts").document(d.id))
        batch.commit()
    for d in gone:
        shutil.rmtree(media_root(db.uid) / d.id, ignore_errors=True)
    log.info("Deleted %d old drafts", len(gone))
    remove_old_media(db, now)
    return (len(gone) + jobs.delete_older(db, "jobRuns", "started_at", now - LOGS_KEPT)
            + jobs.delete_older(db, "llmCalls", "created_at", now - LOGS_KEPT)
            + delete_old_oauth_states(db.client, (now - timedelta(days=1)).timestamp()))


def remove_old_media(db: Db, now: datetime) -> int:
    """Delete the photos and videos of drafts whose newest post (or creation) is over 90 days old; keep the rest."""
    candidates = drafts.with_old_media(db)
    newest = posts.newest_by_draft(db, [d.id for d in candidates])
    old = [d for d in candidates if newest.get(d.id, d.created_at) < now - DRAFTS_KEPT]
    for d in old:
        shutil.rmtree(media_root(db.uid) / d.id, ignore_errors=True)
        d.media, d.media_removed_at = [], now
        drafts.update(db, d, "media", "media_removed_at")
    log.info("Removed the photos and videos of %d drafts", len(old))
    return len(old)
