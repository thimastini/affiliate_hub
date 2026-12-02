"""Old rejected/expired drafts (90 days) and logs (30 days) are deleted, so the free tier's storage stays small."""

from datetime import UTC, datetime, timedelta

from app.jobs.retention import cleanup
from app.services.media import media_root
from app.store import drafts, jobs, posts
from app.store.records import Draft, JobRun, LlmCall, Post

NOW = datetime(2026, 12, 2, 7, 30, tzinfo=UTC)
OLD = NOW - timedelta(days=91)


def draft(db, status, created_at=OLD):
    return drafts.save(db, Draft(id="", product_id="fixture_x", channel="telegram", text="t", status=status,
                                 created_at=created_at))


def test_old_rejected_drafts_and_their_files_are_removed(db, tmp_path):
    old = draft(db, "rejected")
    expired = draft(db, "expired")
    recent = draft(db, "rejected", NOW - timedelta(days=30))
    folder = media_root(db.uid) / old.id
    folder.mkdir(parents=True)
    (folder / "a.jpg").write_bytes(b"x")
    assert cleanup(db, NOW) == 2
    assert drafts.get(db, old.id) is None and drafts.get(db, expired.id) is None
    assert drafts.get(db, recent.id) is not None
    assert not folder.exists()


def test_published_drafts_are_kept(db):
    kept = [draft(db, s) for s in ("published", "pending", "approved", "failed")]
    assert cleanup(db, NOW) == 0
    assert all(drafts.get(db, d.id) for d in kept)


def test_a_rejected_draft_whose_link_went_out_is_kept(db):
    d = draft(db, "expired")
    posts.create(db, Post(number=0, draft_id=d.id, channel="whatsapp", published_at=OLD))
    assert cleanup(db, NOW) == 0
    assert drafts.get(db, d.id) is not None and len(posts.for_draft(db, d.id)) == 1


def test_logs_older_than_30_days_are_removed(db):
    for days in (31, 29):
        jobs.add_history(db, JobRun(id="", job_name="ingest_offers", started_at=NOW - timedelta(days=days), status="ok"))
        drafts.log_llm_call(db, LlmCall(id="", draft_id=None, model="m", pool="free", created_at=NOW - timedelta(days=days)))
    assert cleanup(db, NOW) == 2
    assert len(jobs.history(db, "ingest_offers", 10)) == 1
    assert len(drafts.llm_calls(db, 10)) == 1


def test_cleanup_is_a_daily_job():
    from app.scheduler import JOBS

    assert JOBS["cleanup"].default_cron == "30 4 * * *"
