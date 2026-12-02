from datetime import timedelta

import pytest
from sqlalchemy import select

from app.api.drafts import get_llm_client
from app.config import Settings, get_settings
from app.connectors.fixture import FixtureConnector
from app.jobs.drafting import build_drafts
from app.jobs.ingest import ingest_offers, score_products
from app.models import Draft, LlmCall, Setting
from app.timeutil import now_utc
from tests.test_copywriter import FakeClient, set_pools
from tests.test_llm_core import VALID


@pytest.fixture
def did(session):
    ingest_offers(session, FixtureConnector())
    score_products(session)
    build_drafts(session, per_niche=1)
    session.query(LlmCall).delete()  # drop the template row build_drafts logged (no client)
    session.commit()
    return session.scalar(select(Draft.id))


def test_patch_price_and_link_validation(client, did):
    assert client.patch(f"/api/drafts/{did}", json={"price_override": 0}).status_code == 422
    assert client.patch(f"/api/drafts/{did}", json={"link_override": "http://x"}).status_code == 422
    body = client.patch(f"/api/drafts/{did}", json={"price_override": 19.9, "link_override": "https://s.shopee.com.br/x"}).json()
    assert body["price_override"] == 19.9 and body["effective_price"] == 19.9
    assert body["link_override"] == "https://s.shopee.com.br/x"
    cleared = client.patch(f"/api/drafts/{did}", json={"price_override": None, "link_override": None}).json()
    assert cleared["price_override"] is None and cleared["link_override"] is None


def test_price_override_sets_price_set_at(client, session, did):
    client.patch(f"/api/drafts/{did}", json={"price_override": 25})
    session.expire_all()
    assert session.get(Draft, did).price_set_at is not None


def test_patch_headline_and_text_independently(client, did):
    body = client.patch(f"/api/drafts/{did}", json={"headline": "Novo título"}).json()
    assert body["headline"] == "Novo título"
    assert client.patch(f"/api/drafts/{did}", json={"headline": "x" * 121}).status_code == 422


def test_regenerate_free_and_paid(client, session, did):
    set_pools(session)
    fake = FakeClient({"f1:free": VALID, "p1": VALID})
    client.app.dependency_overrides[get_llm_client] = lambda: fake
    body = client.post(f"/api/drafts/{did}/regenerate", json={"pool": "free"}).json()
    assert body["meta"]["pool"] == "free" and body["has_content"] is True
    body = client.post(f"/api/drafts/{did}/regenerate", json={"pool": "paid"}).json()
    assert body["meta"]["pool"] == "paid"
    assert fake.calls == ["f1:free", "p1"]
    assert client.post(f"/api/drafts/{did}/regenerate", json={"pool": "x"}).status_code == 422


def test_regenerate_rejected_on_published(client, session, did):
    d = session.get(Draft, did)
    d.status = "published"
    session.commit()
    assert client.post(f"/api/drafts/{did}/regenerate", json={"pool": "free"}).status_code == 409


def test_texts_endpoint(client, did):
    texts = client.get(f"/api/drafts/{did}/texts").json()
    assert texts["telegram_html"].splitlines()[-1] == "#publi"
    assert "#publi" in texts["instagram"][:160]
    assert "Parceria paga" in texts["labels"]["instagram"]


def test_llm_settings_roundtrip_and_no_key_leak(client):
    client.app.dependency_overrides[get_settings] = lambda: Settings(openrouter_api_key="sk-or-SECRET")
    cfg = client.get("/api/settings/llm").json()
    assert cfg["api_key"] == "configured" and "SECRET" not in client.get("/api/settings/llm").text
    new = {"free": ["a:free", "b:free"], "paid": ["c"], "paid_enabled": False, "paid_daily_cap": 10}
    assert client.put("/api/settings/llm", json=new).status_code == 200
    got = client.get("/api/settings/llm").json()
    assert {k: got[k] for k in new} == new
    assert client.put("/api/settings/llm", json={**new, "free": [" "]}).status_code == 422
    assert client.put("/api/settings/llm", json={**new, "paid_daily_cap": -1}).status_code == 422


def test_status_counts_since_ack(client, session, did):
    session.add(Setting(key="llm", value={"free_enabled": True}))  # paid copy only alerts when free should write
    session.add_all([
        LlmCall(draft_id=did, model="p1", pool="paid", ok=True, created_at=now_utc() - timedelta(minutes=5)),
        LlmCall(draft_id=did, model=None, pool="template", ok=False, error="all failed", created_at=now_utc() - timedelta(minutes=4)),
        LlmCall(draft_id=did, model="f1:free", pool="free", ok=True, created_at=now_utc() - timedelta(minutes=3)),
    ])
    session.commit()
    alert = client.get("/api/llm/status").json()["alert"]
    assert (alert["count"], alert["paid"], alert["template"]) == (2, 1, 1)
    assert alert["last_error"] == "all failed"
    assert len(client.get("/api/llm/status").json()["recent"]) >= 3
    client.post("/api/llm/ack")
    assert client.get("/api/llm/status").json()["alert"]["count"] == 0


def test_failed_paid_attempts_are_not_counted_as_paid_use(client, session, did):
    session.add(LlmCall(draft_id=did, model="p1", pool="paid", ok=False, error="rate_limit: x"))
    session.commit()
    alert = client.get("/api/llm/status").json()["alert"]
    assert (alert["count"], alert["paid"]) == (0, 0)


def test_draft_reports_what_its_ai_copy_cost(client, session, did):
    assert client.get("/api/drafts?status=pending").json()[0]["ai_cost"] is None
    session.add_all([
        LlmCall(draft_id=did, model="p1", pool="paid", ok=False, error="invalid: x", cost=0.0001),
        LlmCall(draft_id=did, model="p1", pool="paid", ok=True, cost=0.0002),
        LlmCall(draft_id=did, model="f1:free", pool="free", ok=True, cost=0),
    ])
    session.commit()
    assert client.get("/api/drafts?status=pending").json()[0]["ai_cost"] == pytest.approx(0.0003)


def test_published_drafts_say_when_they_went_out(client, session, did):
    from datetime import UTC, datetime

    from app.models import Post
    from app.services.links import MANUAL

    d = session.get(Draft, did)
    d.status = "published"
    session.add_all([
        Post(draft_id=did, channel="telegram", external_post_id="m1", published_at=datetime(2026, 12, 1, 13, 34, tzinfo=UTC)),
        Post(draft_id=did, channel="whatsapp", external_post_id=MANUAL, published_at=datetime(2026, 12, 1, 18, tzinfo=UTC)),
    ])
    session.commit()
    got = client.get("/api/drafts?status=published").json()[0]["published_at"]
    assert got.startswith("2026-12-01T13:34")  # the bot's post, not the later hand copy
    assert client.get("/api/drafts?status=pending").json() == []


def test_draft_counts_per_status(client, session, did):
    session.get(Draft, did).status = "approved"
    session.commit()
    counts = client.get("/api/drafts/counts").json()
    assert counts["approved"] == 1 and "published" not in counts
