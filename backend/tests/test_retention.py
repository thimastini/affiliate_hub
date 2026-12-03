"""Old rejected/expired drafts (90 days) and logs (30 days) are deleted, so the free tier's storage stays small."""

from datetime import UTC, datetime, timedelta

from app.jobs.retention import cleanup, remove_old_media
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


def with_files(db, status, created_at=OLD):
    d = draft(db, status, created_at)
    d.media = [{"file": "a.jpg", "kind": "photo", "content_type": "image/jpeg", "size": 1, "original_name": "a.jpg",
                "position": 0, "created_at": created_at}]
    drafts.save(db, d)
    folder = media_root(db.uid) / d.id
    folder.mkdir(parents=True)
    (folder / "a.jpg").write_bytes(b"x")
    return d, folder


def test_files_go_90_days_after_the_newest_post_and_the_draft_stays(db):
    d, folder = with_files(db, "published", NOW - timedelta(days=200))
    for days in (100, 95):
        posts.create(db, Post(number=0, draft_id=d.id, channel="telegram", published_at=NOW - timedelta(days=days)))
    assert remove_old_media(db, NOW) == 1
    after = drafts.get(db, d.id)
    assert not folder.exists()
    assert after.media == [] and after.media_removed_at == NOW and after.text == "t"
    assert len(posts.for_draft(db, d.id)) == 2


def test_a_recent_hand_shared_post_keeps_the_files(db):
    d, folder = with_files(db, "published", NOW - timedelta(days=200))
    posts.create(db, Post(number=0, draft_id=d.id, channel="whatsapp", published_at=NOW - timedelta(days=10)))
    assert remove_old_media(db, NOW) == 0
    assert folder.exists() and drafts.get(db, d.id).media


def test_a_draft_without_posts_counts_from_its_creation(db):
    old, old_folder = with_files(db, "rejected", NOW - timedelta(days=91))
    young, young_folder = with_files(db, "expired", NOW - timedelta(days=89))
    assert remove_old_media(db, NOW) == 1
    assert not old_folder.exists() and young_folder.exists()


def test_open_drafts_keep_their_files_however_old(db):
    kept = [with_files(db, s, NOW - timedelta(days=400)) for s in ("pending", "approved", "failed")]
    assert remove_old_media(db, NOW) == 0
    assert all(folder.exists() and drafts.get(db, d.id).media for d, folder in kept)


def test_a_missing_folder_is_fine(db):
    d, folder = with_files(db, "published")
    folder.joinpath("a.jpg").unlink()
    folder.rmdir()
    assert remove_old_media(db, NOW) == 1
    after = drafts.get(db, d.id)
    assert after.media == [] and after.media_removed_at == NOW


def test_cleanup_removes_old_media_of_kept_drafts(db, caplog):
    d, folder = with_files(db, "expired")
    posts.create(db, Post(number=0, draft_id=d.id, channel="whatsapp", published_at=OLD))  # shared: draft stays
    caplog.set_level("INFO")
    assert cleanup(db, NOW) == 0  # documents deleted; files don't count
    assert not folder.exists() and drafts.get(db, d.id).media == []
    assert "Removed the photos and videos of 1 drafts" in caplog.text


def test_the_api_says_when_files_were_removed(db):
    from app.api.drafts import draft_dict
    from app.store.records import Product

    d, _ = with_files(db, "published")
    product = Product(id="fixture_x", program="fixture", external_id="x", title="X", url="https://x")
    assert draft_dict(drafts.get(db, d.id), product)["media_removed_at"] is None
    remove_old_media(db, NOW)
    assert draft_dict(drafts.get(db, d.id), product)["media_removed_at"] == NOW
