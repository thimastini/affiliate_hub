"""Job status and history in Firestore."""

from datetime import UTC, datetime, timedelta

from app.store import jobs
from app.store.records import JobRun

NOW = datetime(2026, 12, 2, 15, tzinfo=UTC)


def test_status_is_one_doc_per_job(db):
    jobs.record_status(db, JobRun(id="", job_name="publish_due", started_at=NOW, status="ok", message="0 posts published"))
    jobs.record_status(db, JobRun(id="", job_name="publish_due", started_at=NOW, status="failed", message="x"))
    assert [(r.job_name, r.status) for r in jobs.statuses(db)] == [("publish_due", "failed")]


def test_history_is_newest_first_per_job(db):
    for i in range(3):
        jobs.add_history(db, JobRun(id="", job_name="ingest_offers", started_at=NOW + timedelta(minutes=i), status="ok"))
    jobs.add_history(db, JobRun(id="", job_name="publish_due", started_at=NOW, status="ok"))
    got = jobs.history(db, "ingest_offers", 2)
    assert [r.started_at for r in got] == [NOW + timedelta(minutes=2), NOW + timedelta(minutes=1)]


def test_old_history_and_logs_are_deleted_in_batches(db):
    jobs.add_history(db, JobRun(id="", job_name="x", started_at=NOW - timedelta(days=40), status="ok"))
    jobs.add_history(db, JobRun(id="", job_name="x", started_at=NOW, status="ok"))
    assert jobs.delete_older(db, "jobRuns", "started_at", NOW - timedelta(days=30)) == 1
    assert len(jobs.history(db, "x", 10)) == 1
