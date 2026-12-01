"""Regression tests for the deferred minor review findings."""

import threading
import time
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import create_engine, func, select

from app.connectors.fixture import FixtureConnector
from app.jobs.drafting import build_drafts
from app.jobs.ingest import ingest_offers, score_products
from app.llm.brief import build_messages
from app.llm.openrouter import LLMError, LLMResult, OpenRouterClient
from app.models import Base, Draft, LlmCall
from app.services import copywriter
from app.services.copywriter import write_copy
from tests.test_copywriter import FakeClient, set_pools
from tests.test_llm_core import FACTS, VALID

NOW = datetime(2026, 12, 1, 15, 0, tzinfo=UTC)


@pytest.fixture
def engine(tmp_path):
    """A file database: the concurrency test runs two threads, and the shared in-memory connection races."""
    eng = create_engine(f"sqlite:///{tmp_path / 'minors.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(eng)
    return eng


@pytest.fixture
def drafts(session):
    ingest_offers(session, FixtureConnector())
    score_products(session)
    build_drafts(session, per_niche=3)
    session.query(LlmCall).delete()
    session.commit()
    return session.scalars(select(Draft).order_by(Draft.id)).all()


# M1: only billed paid attempts count against the daily cap ------------------------------

def test_unbilled_paid_failures_do_not_use_up_the_cap(session, drafts):
    set_pools(session, free=[], paid_daily_cap=1)
    session.add(LlmCall(draft_id=drafts[0].id, model="p0", pool="paid", ok=False, error="rate_limit: x"))
    session.add(LlmCall(draft_id=drafts[0].id, model="p0", pool="paid", ok=False, error="not_found: gone"))
    session.commit()
    assert write_copy(session, drafts[0], FakeClient({"p1": VALID}), now=NOW) == "paid"


def test_billed_invalid_paid_answers_count_against_the_cap(session, drafts):
    set_pools(session, free=[], paid_daily_cap=1)
    session.add(LlmCall(draft_id=drafts[0].id, model="p0", pool="paid", ok=False, error="invalid: message: missing"))
    session.commit()
    assert write_copy(session, drafts[0], FakeClient({"p1": VALID}), now=NOW) == "template"


# M4: cooldowns start when the failure happens, not when the draft started -------------------

def test_cooldown_starts_at_the_failure_time(session, drafts, monkeypatch):
    set_pools(session)
    ticks = iter([0.0, 40.0, 40.0, 40.0, 40.0, 40.0])
    monkeypatch.setattr(copywriter, "_clock", lambda: next(ticks, 40.0))
    write_copy(session, drafts[0], FakeClient({"f1:free": LLMError("rate_limit", "x", retry_after=60), "f2:free": VALID}), now=NOW)
    assert copywriter.COOLDOWNS["f1:free"] == NOW + timedelta(seconds=40 + 60)


# M5: an unknown model id (OpenRouter answers 400) is not_found, without a second call ------

def test_invalid_model_id_400_is_not_found_and_not_retried():
    calls = []

    def handler(req):
        calls.append(1)
        return httpx.Response(400, json={"error": {"message": "x-ai/nope is not a valid model ID"}})

    c = OpenRouterClient("k", client=httpx.Client(transport=httpx.MockTransport(handler)), sleep=lambda s: None)
    with pytest.raises(LLMError) as e:
        c.complete("x-ai/nope", build_messages(FACTS))
    assert e.value.kind == "not_found" and len(calls) == 1


# M6: regenerate stops trying more models after its time budget ---------------------------

def test_deadline_stops_trying_more_models(session, drafts, monkeypatch):
    set_pools(session)
    ticks = iter([0.0, 0.0, 100.0, 100.0, 100.0])
    monkeypatch.setattr(copywriter, "_clock", lambda: next(ticks, 100.0))
    client = FakeClient({"f1:free": LLMError("timeout", "slow"), "f2:free": VALID})
    with pytest.raises(copywriter.CopyUnavailable, match="time limit"):
        write_copy(session, drafts[0], client, mode="free", now=NOW, deadline_s=90)
    assert client.calls == ["f1:free"]


# M8: two simultaneous runs can't overshoot the paid cap ----------------------------------

def test_paid_cap_holds_under_concurrency(session_factory, session, drafts):
    set_pools(session, free=[], paid_daily_cap=1)
    ids = [d.id for d in drafts[:2]]

    class Slow(FakeClient):
        def complete(self, model, messages, strict_schema=True):
            time.sleep(0.2)  # both threads would pass an unlocked cap check here
            return LLMResult(VALID, model, 1, 1, 0.0001, 200)

    results = []

    def run(did):
        with session_factory() as s:
            results.append(write_copy(s, s.get(Draft, did), Slow({}), now=NOW))

    threads = [threading.Thread(target=run, args=(i,)) for i in ids]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(results) == ["paid", "template"]
    with session_factory() as s:
        assert s.scalar(select(func.count(LlmCall.id)).where(LlmCall.pool == "paid", LlmCall.ok)) == 1
