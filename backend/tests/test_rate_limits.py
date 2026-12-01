import json
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import select

from app.connectors.fixture import FixtureConnector
from app.jobs.drafting import build_drafts
from app.jobs.ingest import ingest_offers, score_products
from app.llm import openrouter
from app.llm.brief import build_messages
from app.llm.openrouter import LLMError, OpenRouterClient
from app.models import Draft, LlmCall
from app.services import copywriter
from app.services.copywriter import write_copy
from tests.test_copywriter import FakeClient, set_pools
from tests.test_llm_core import FACTS, VALID, ok_response

NOW = datetime(2026, 12, 1, 15, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def _clear_state():
    copywriter.COOLDOWNS.clear()
    openrouter._last_free_call[0] = 0.0
    yield
    copywriter.COOLDOWNS.clear()


def client_for(response, now=1_000.0):
    return OpenRouterClient("k", client=httpx.Client(transport=httpx.MockTransport(lambda req: response)),
                            clock=lambda: now, sleep=lambda s: None)


def test_429_retry_after_seconds_is_read():
    resp = httpx.Response(429, headers={"Retry-After": "30"}, json={"error": {"message": "Rate limit exceeded"}})
    with pytest.raises(LLMError) as e:
        client_for(resp).complete("m:free", build_messages(FACTS))
    assert e.value.kind == "rate_limit" and e.value.retry_after == 30


def test_429_ratelimit_reset_epoch_ms_is_read():
    now = 1_000.0
    resp = httpx.Response(429, headers={"X-RateLimit-Reset": str(int((now + 45) * 1000))},
                          json={"error": {"message": "free-models-per-day"}})
    with pytest.raises(LLMError) as e:
        client_for(resp, now=now).complete("m:free", build_messages(FACTS))
    assert e.value.retry_after == pytest.approx(45, abs=1)


def test_503_with_retry_after_counts_as_rate_limit():
    resp = httpx.Response(503, headers={"Retry-After": "12"}, json={"error": {"message": "overloaded"}})
    with pytest.raises(LLMError) as e:
        client_for(resp).complete("m", build_messages(FACTS))
    assert e.value.kind == "rate_limit" and e.value.retry_after == 12


def test_429_without_headers_has_no_retry_after():
    resp = httpx.Response(429, json={"error": {"message": "x"}})
    with pytest.raises(LLMError) as e:
        client_for(resp).complete("m", build_messages(FACTS))
    assert e.value.retry_after is None


def test_free_calls_are_spaced_to_stay_under_20_per_minute():
    clock = {"t": 100.0}
    slept = []

    def sleep(s):
        slept.append(s)
        clock["t"] += s

    c = OpenRouterClient("k", client=httpx.Client(transport=httpx.MockTransport(lambda r: ok_response(json.dumps(VALID)))),
                         clock=lambda: clock["t"], sleep=sleep)
    c.complete("a:free", build_messages(FACTS))
    c.complete("b:free", build_messages(FACTS))
    assert slept and slept[-1] == pytest.approx(openrouter.FREE_MIN_INTERVAL)
    c.complete("paid-model", build_messages(FACTS))  # paid calls aren't paced
    assert len(slept) == 1


@pytest.fixture
def two_drafts(session):
    ingest_offers(session, FixtureConnector())
    score_products(session)
    build_drafts(session, per_niche=2)
    session.query(LlmCall).delete()
    session.commit()
    return session.scalars(select(Draft).order_by(Draft.id)).all()


def test_rate_limited_model_cools_down_and_is_skipped(session, two_drafts):
    set_pools(session)
    client = FakeClient({"f1:free": LLMError("rate_limit", "x", retry_after=120), "f2:free": VALID})
    write_copy(session, two_drafts[0], client, now=NOW)
    write_copy(session, two_drafts[1], client, now=NOW + timedelta(seconds=30))
    assert client.calls == ["f1:free", "f2:free", "f2:free"]  # f1 not retried while cooling down
    write_copy(session, two_drafts[1], client, now=NOW + timedelta(seconds=121))
    assert client.calls[-2] == "f1:free"  # tried again after the cooldown


def test_rate_limit_without_hint_uses_default_cooldown(session, two_drafts):
    set_pools(session)
    client = FakeClient({"f1:free": LLMError("rate_limit", "x"), "f2:free": VALID})
    write_copy(session, two_drafts[0], client, now=NOW)
    # The cooldown starts when the failure happens (a few ms after NOW in this test).
    rest = copywriter.COOLDOWNS["f1:free"] - NOW
    assert timedelta(seconds=copywriter.DEFAULT_COOLDOWN) <= rest < timedelta(seconds=copywriter.DEFAULT_COOLDOWN + 1)


def test_status_reports_free_pool_availability(client, session):
    set_pools(session)
    from app.timeutil import now_utc

    body = client.get("/api/llm/status").json()
    assert body["free"] == {"enabled": True, "available": True, "available_at": None}
    soon, later = now_utc() + timedelta(minutes=2), now_utc() + timedelta(minutes=9)
    copywriter.COOLDOWNS.update({"f1:free": later, "f2:free": soon})
    free = client.get("/api/llm/status").json()["free"]
    assert free["available"] is False
    assert datetime.fromisoformat(free["available_at"]) == soon  # the first free model to come back
    copywriter.COOLDOWNS["f2:free"] = now_utc() - timedelta(seconds=1)  # expired
    assert client.get("/api/llm/status").json()["free"]["available"] is True


def test_status_free_unavailable_without_free_models(client, session):
    set_pools(session, free=[])
    assert client.get("/api/llm/status").json()["free"] == {"enabled": True, "available": False, "available_at": None}


def test_all_models_cooling_down_goes_to_template_without_calls(session, two_drafts):
    set_pools(session, paid_enabled=False)
    for m in ("f1:free", "f2:free"):
        copywriter.COOLDOWNS[m] = NOW + timedelta(minutes=5)
    client = FakeClient({"f1:free": VALID})
    assert write_copy(session, two_drafts[0], client, now=NOW) == "template"
    assert client.calls == []
    assert "cooling down" in session.scalar(select(LlmCall.error).order_by(LlmCall.id.desc()))
