import pytest
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import select

from app import scheduler as sched_mod
from app.config import Settings
from app.connectors.shopee import ShopeeError
from app.models import JobRun, Setting
from app.scheduler import JOBS, JobSpec, build_scheduler, reschedule, run_job

SETTINGS = Settings(shopee_app_id=None, shopee_app_secret=None, publish_enabled=False)


def test_run_job_records_success(session_factory, session):
    run = run_job("ingest_offers", session_factory, SETTINGS)
    assert run.status == "success"
    assert run.finished_at is not None
    with session_factory() as s:
        assert s.scalar(select(JobRun.status)) == "success"


def test_run_job_records_failure_message_and_does_not_raise(session_factory, session, monkeypatch):
    def boom(session, ctx):
        raise ShopeeError("rate limit", 10030)

    monkeypatch.setitem(JOBS, "ingest_offers", JobSpec("ingest_offers", boom, "0 6 * * *"))
    run = run_job("ingest_offers", session_factory, SETTINGS)
    assert run.status == "failed"
    assert "10030" in run.message


def test_scheduler_job_defaults(session_factory, session):
    s = build_scheduler(session_factory, SETTINGS)
    s.start(paused=True)  # job defaults are applied when the scheduler starts
    jobs = {j.id: j for j in s.get_jobs()}
    s.shutdown(wait=False)
    assert set(jobs) == {"ingest_offers", "build_drafts", "publish_due", "import_conversions"}
    assert str(jobs["publish_due"].trigger) == str(CronTrigger.from_crontab("*/5 * * * *", timezone="America/Sao_Paulo"))
    for j in jobs.values():
        assert j.coalesce is True
        assert j.max_instances == 1
        assert j.misfire_grace_time == 3600


def test_scheduler_uses_saved_schedules(session_factory, session):
    session.add(Setting(key="schedules", value={"build_drafts": "30 9 * * *"}))
    session.commit()
    s = build_scheduler(session_factory, SETTINGS)
    assert str(s.get_job("build_drafts").trigger) == str(
        CronTrigger.from_crontab("30 9 * * *", timezone="America/Sao_Paulo")
    )


def test_reschedule_updates_trigger(session_factory, session):
    s = build_scheduler(session_factory, SETTINGS)
    reschedule(s, "publish_due", "*/10 * * * *")
    assert "*/10" in str(s.get_job("publish_due").trigger)


def test_reschedule_rejects_invalid_cron(session_factory, session):
    s = build_scheduler(session_factory, SETTINGS)
    with pytest.raises(ValueError):
        reschedule(s, "publish_due", "not a cron")
