import pytest
from apscheduler.triggers.cron import CronTrigger

from app import scheduler as sched
from app.config import Settings
from app.connectors.shopee import ShopeeError
from app.scheduler import JOBS, JobSpec, build_scheduler, run_job, sync_user_jobs
from app.store import Db, jobs
from app.store.users import ensure_user, put_setting

SETTINGS = Settings(shopee_app_id=None, shopee_app_secret=None,
                    allowed_emails="a@example.com,b@example.com")


@pytest.fixture
def people(fs):
    ensure_user(fs, "a", "a@example.com", "A")
    ensure_user(fs, "b", "b@example.com", "B")
    return fs


def fake(monkeypatch, name, func):
    monkeypatch.setitem(JOBS, name, JobSpec(name, func, JOBS[name].default_cron))


def test_run_job_records_success(people):
    run = run_job("ingest_offers", people, "a", SETTINGS)
    assert run.status == "success" and run.finished_at is not None
    assert sched.STATUS[("a", "ingest_offers")] is run
    assert [r.status for r in jobs.statuses(Db(people, "a"))] == ["success"]


def test_runs_that_did_nothing_leave_no_history(people, monkeypatch):
    fake(monkeypatch, "publish_due", lambda db, ctx: "0 posts published")
    run_job("publish_due", people, "a", SETTINGS)
    db = Db(people, "a")
    assert jobs.history(db, "publish_due", 10) == []
    assert jobs.statuses(db)[0].message == "0 posts published"
    fake(monkeypatch, "publish_due", lambda db, ctx: "1 posts published")
    run_job("publish_due", people, "a", SETTINGS)
    assert [r.message for r in jobs.history(db, "publish_due", 10)] == ["1 posts published"]


def test_failed_runs_are_kept_and_never_raise(people, monkeypatch):
    def boom(db, ctx):
        raise ShopeeError("rate limit", 10030)

    fake(monkeypatch, "ingest_offers", boom)
    run = run_job("ingest_offers", people, "a", SETTINGS)
    assert run.status == "failed" and "10030" in run.message
    assert [r.status for r in jobs.history(Db(people, "a"), "ingest_offers", 10)] == ["failed"]


def test_same_job_for_the_same_person_never_runs_twice_at_once(people):
    lock = sched._job_locks[("a", "publish_due")]
    with lock:
        assert run_job("publish_due", people, "a", SETTINGS).status == "skipped"
        assert run_job("publish_due", people, "b", SETTINGS).status == "success"  # another person's isn't held


def test_each_person_gets_their_own_jobs(people):
    s = build_scheduler(people, SETTINGS)
    s.start(paused=True)  # job defaults are applied when the scheduler starts
    found = {j.id: j for j in s.get_jobs() if not j.id.startswith("refresh_categories")}  # the service's own jobs
    s.shutdown(wait=False)
    assert set(found) == {f"{name}:{uid}" for name in JOBS for uid in ("a", "b")}
    assert str(found["publish_due:a"].trigger) == str(CronTrigger.from_crontab("*/5 * * * *", timezone="America/Sao_Paulo"))
    for j in found.values():
        assert (j.coalesce, j.max_instances, j.misfire_grace_time) == (True, 1, 3600)


def test_saved_schedules_are_used_and_synced(people):
    put_setting(Db(people, "a"), "schedules", {"build_drafts": "30 9 * * *"})
    s = build_scheduler(people, SETTINGS)
    assert str(s.get_job("build_drafts:a").trigger) == str(CronTrigger.from_crontab("30 9 * * *", timezone="America/Sao_Paulo"))
    assert "30 9" not in str(s.get_job("build_drafts:b").trigger)
    put_setting(Db(people, "b"), "schedules", {"publish_due": "*/10 * * * *"})
    sync_user_jobs(s, people, "b", SETTINGS)
    assert "*/10" in str(s.get_job("publish_due:b").trigger)


def test_a_new_person_gets_jobs_on_sync(people):
    s = build_scheduler(people, SETTINGS)
    ensure_user(people, "c", "c@example.com", "C")
    sync_user_jobs(s, people, "c", SETTINGS)
    assert s.get_job("publish_due:c") is not None


def test_status_is_loaded_at_startup(people):
    run_job("ingest_offers", people, "a", SETTINGS)
    sched.STATUS.clear()
    assert sorted(sched.load_status(people, SETTINGS)) == ["a", "b"]
    assert sched.STATUS[("a", "ingest_offers")].status == "success"


def test_people_no_longer_allowed_get_no_jobs(people):
    """Taking an email off ALLOWED_EMAILS stops that person's jobs too, not only their sign-in."""
    only_a = SETTINGS.model_copy(update={"allowed_emails": "a@example.com"})
    found = {j.id for j in build_scheduler(people, only_a).get_jobs()} - {"refresh_categories", "refresh_categories_now"}  # the service's own
    assert found == {f"{name}:a" for name in JOBS}
    assert sched.load_status(people, only_a) == ["a"]


def test_the_category_refresh_runs_once_for_the_whole_service(people):
    scheduler = build_scheduler(people, SETTINGS)
    assert [j.id for j in scheduler.get_jobs()].count("refresh_categories") == 1


def test_the_category_refresh_uses_the_first_person_with_shopee_keys(people, monkeypatch):
    from app.connectors.shopee import ShopeeConnector

    used = []

    class Keyed(ShopeeConnector):
        def __init__(self, uid):
            super().__init__("app", "secret")
            self.uid = uid

        def fetch_top_categories(self):
            used.append(self.uid)
            return [("100636", "Home & Living")]

        def fetch_feed_categories(self):
            return []

    monkeypatch.setattr(sched, "get_connector",
                        lambda settings, db: Keyed(db.uid) if db.uid == "b" else sched.FixtureConnector())
    assert "1 categories from Shopee" in sched.refresh_categories_job(people, SETTINGS)
    assert used == ["b"]


def test_without_shopee_keys_the_category_list_stays_as_it_was(people):
    from app.store import categories

    categories.seed_shared_if_empty(people)
    before = categories.shared(people)
    assert sched.refresh_categories_job(people, SETTINGS) == "no Shopee keys: the category list stays as it was"
    assert categories.shared(people) == before


def test_the_category_refresh_runs_at_startup_until_subcategories_have_names(people):
    from app.store import categories
    from app.store.records import ShopeeCategory

    categories.seed_shared_if_empty(people)  # the seed's subcategories don't count: the real list has hundreds
    assert build_scheduler(people, SETTINGS).get_job("refresh_categories_now") is not None
    categories.save_shared(people, [ShopeeCategory(id=str(300000 + i), level=2, parent="100636", name_pt=f"S{i}")
                                    for i in range(sched.NAMED_SUBCATEGORIES)])
    assert build_scheduler(people, SETTINGS).get_job("refresh_categories_now") is None


def test_the_category_refresh_tries_the_next_person_when_keys_fail(people, monkeypatch):
    from app.connectors.shopee import ShopeeConnector

    class Keyed(ShopeeConnector):
        def __init__(self, uid):
            super().__init__("app", "secret")
            self.uid = uid

        def fetch_top_categories(self):
            if self.uid == "a":
                raise RuntimeError("invalid credentials")
            return [("100636", "Home & Living")]

        def fetch_feed_categories(self):
            return []

    monkeypatch.setattr(sched, "get_connector", lambda settings, db: Keyed(db.uid))
    assert "1 categories from Shopee" in sched.refresh_categories_job(people, SETTINGS)


def test_a_run_keeps_only_what_its_job_logged_through_the_app(people, monkeypatch):
    import logging
    import threading

    def job(db, ctx):
        logging.getLogger("app.jobs.ingest").info("searching %s", "Beleza")
        logging.getLogger("httpx").warning("POST https://api.telegram.org/botSECRET/sendMessage")  # never caught
        t = threading.Thread(target=lambda: logging.getLogger("app.x").info("another thread"))
        t.start()
        t.join()
        return "1 products saved"

    fake(monkeypatch, "ingest_offers", job)
    run = run_job("ingest_offers", people, "a", SETTINGS)
    assert [(line["level"], line["msg"]) for line in run.log] == [("info", "searching Beleza")]
    (stored,) = jobs.history(Db(people, "a"), "ingest_offers", 10)
    assert (stored.id, stored.log) == (run.id, run.log) and run.id


def test_a_running_job_shows_its_lines_so_far_and_a_long_log_is_capped(people, monkeypatch):
    import logging

    from app import joblog

    seen = []

    def chatty(db, ctx):
        logging.getLogger("app.x").info("first")
        seen.append(list(sched.STATUS[("a", "ingest_offers")].log))
        for i in range(joblog.MAX_LINES + 50):
            logging.getLogger("app.x").info("line %d %s", i, "x" * 1000)
        return "1 products saved"

    fake(monkeypatch, "ingest_offers", chatty)
    run = run_job("ingest_offers", people, "a", SETTINGS)
    assert [line["msg"] for line in seen[0]] == ["first"]
    assert len(run.log) == joblog.MAX_LINES and max(len(line["msg"]) for line in run.log) == joblog.MAX_CHARS


def test_a_running_job_counts_what_it_changes_so_pages_refresh_only_then(people, monkeypatch):
    from decimal import Decimal

    from app.api.jobs import run_dict
    from app.store import catalog
    from app.store.records import Product

    seen = []

    def job(db, ctx):
        for ext in ("1", "2"):
            catalog.save_product(db, Product(id=f"fixture_{ext}", program="fixture", external_id=ext, title=ext,
                                             url="https://x", price=Decimal("40"), category_id="n1"))
        seen.append(run_dict(sched.STATUS[("a", "ingest_offers")])["changes"])
        catalog.delete_product(db, "fixture_1")
        return "1 products saved"

    fake(monkeypatch, "ingest_offers", job)
    run = run_job("ingest_offers", people, "a", SETTINGS)
    assert seen == [2] and run.changes == 3
    catalog.delete_product(Db(people, "a"), "fixture_2")  # outside a job: counted nowhere
    assert run.changes == 3
