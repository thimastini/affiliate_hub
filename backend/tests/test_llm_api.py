from datetime import timedelta

import pytest
from app.api.drafts import get_llm_client
from app.config import Settings, get_settings
from app.store import drafts
from app.store.records import LlmCall
from app.store.users import put_setting
from app.timeutil import now_utc
from tests.helpers import seeded_draft, set_pools
from tests.test_copywriter import FakeClient
from tests.test_llm_core import VALID


@pytest.fixture
def did(client, db):
    return seeded_draft(db).id


def log(db, did, **fields):
    drafts.log_llm_call(db, LlmCall(id="", draft_id=did, **fields))


def test_patch_price_and_link_validation(client, did):
    assert client.patch(f"/api/drafts/{did}", json={"price_override": 0}).status_code == 422
    assert client.patch(f"/api/drafts/{did}", json={"link_override": "http://x"}).status_code == 422
    body = client.patch(f"/api/drafts/{did}", json={"price_override": 19.9, "link_override": "https://s.shopee.com.br/x"}).json()
    assert body["price_override"] == 19.9 and body["effective_price"] == 19.9
    assert body["link_override"] == "https://s.shopee.com.br/x"
    cleared = client.patch(f"/api/drafts/{did}", json={"price_override": None, "link_override": None}).json()
    assert cleared["price_override"] is None and cleared["link_override"] is None


def test_price_override_sets_price_set_at(client, db, did):
    client.patch(f"/api/drafts/{did}", json={"price_override": 25})
    assert drafts.get(db, did).price_set_at is not None


def test_patch_headline_and_text_independently(client, did):
    body = client.patch(f"/api/drafts/{did}", json={"headline": "Novo título"}).json()
    assert body["headline"] == "Novo título"
    assert client.patch(f"/api/drafts/{did}", json={"headline": "x" * 121}).status_code == 422


def test_regenerate_free_and_paid(client, db, did):
    set_pools(db)
    fake = FakeClient({"f1:free": VALID, "p1": VALID})
    client.app.dependency_overrides[get_llm_client] = lambda: fake
    body = client.post(f"/api/drafts/{did}/regenerate", json={"pool": "free"}).json()
    assert body["meta"]["pool"] == "free" and body["has_content"] is True
    body = client.post(f"/api/drafts/{did}/regenerate", json={"pool": "paid"}).json()
    assert body["meta"]["pool"] == "paid"
    assert fake.calls == ["f1:free", "p1"]
    assert client.post(f"/api/drafts/{did}/regenerate", json={"pool": "x"}).status_code == 422


def test_regenerate_rejected_on_published(client, db, did):
    d = drafts.get(db, did)
    d.status = "published"
    drafts.save(db, d)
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


def test_status_counts_since_ack(client, db, did):
    put_setting(db, "llm", {"free_enabled": True})  # paid copy only alerts when free should write
    log(db, did, model="p1", pool="paid", ok=True, created_at=now_utc() - timedelta(minutes=5))
    log(db, did, model=None, pool="template", ok=False, error="all failed", created_at=now_utc() - timedelta(minutes=4))
    log(db, did, model="f1:free", pool="free", ok=True, created_at=now_utc() - timedelta(minutes=3))
    alert = client.get("/api/llm/status").json()["alert"]
    assert (alert["count"], alert["paid"], alert["template"]) == (2, 1, 1)
    assert alert["last_error"] == "all failed"
    assert len(client.get("/api/llm/status").json()["recent"]) >= 3
    client.post("/api/llm/ack")
    assert client.get("/api/llm/status").json()["alert"]["count"] == 0


def test_failed_paid_attempts_are_not_counted_as_paid_use(client, db, did):
    log(db, did, model="p1", pool="paid", ok=False, error="rate_limit: x")
    alert = client.get("/api/llm/status").json()["alert"]
    assert (alert["count"], alert["paid"]) == (0, 0)


def test_draft_reports_what_its_ai_copy_cost(client, db, did):
    assert client.get("/api/drafts?status=pending").json()[0]["ai_cost"] is None
    log(db, did, model="p1", pool="paid", ok=False, error="invalid: x", cost=0.0001)
    log(db, did, model="p1", pool="paid", ok=True, cost=0.0002)
    log(db, did, model="f1:free", pool="free", ok=True, cost=0)
    assert client.get("/api/drafts?status=pending").json()[0]["ai_cost"] == pytest.approx(0.0003)


def test_published_drafts_say_when_they_went_out(client, db, did):
    from datetime import UTC, datetime

    d = drafts.get(db, did)
    d.status, d.last_published_at = "published", datetime(2026, 12, 1, 13, 34, tzinfo=UTC)  # set by the bot's post only
    drafts.save(db, d)
    got = client.get("/api/drafts?status=published").json()[0]["published_at"]
    assert got.startswith("2026-12-01T13:34")  # the bot's post, not the later hand copy
    assert client.get("/api/drafts?status=pending").json() == []


def test_draft_counts_per_status(client, db, did):
    d = drafts.get(db, did)
    d.status = "approved"
    drafts.save(db, d)
    counts = client.get("/api/drafts/counts").json()
    assert counts["approved"] == 1 and "published" not in counts


def test_alert_counts_every_event_since_the_ack(client, db, did):
    """Counted on the server, not by reading each call: 205 fallbacks show as 205."""
    start = now_utc() - timedelta(hours=1)
    for i in range(205):
        log(db, did, model=None, pool="template", ok=False, error=f"e{i}", created_at=start + timedelta(seconds=i))
    alert = client.get("/api/llm/status").json()["alert"]
    assert (alert["count"], alert["template"], alert["last_error"]) == (205, 205, "e204")


def test_draft_a_product_now(client, db, did):
    pid = drafts.get(db, did).product_id
    assert client.post(f"/api/products/{pid}/draft").status_code == 409  # already has a waiting draft
    client.post(f"/api/drafts/{did}/reject")
    body = client.post(f"/api/products/{pid}/draft").json()
    assert body["product_id"] == pid and body["status"] == "pending" and body["has_content"]
    listed = {p["id"]: p["has_draft"] for p in client.get("/api/products?limit=200").json()["items"]}
    assert listed[pid] and not all(listed.values())
    # "Em rascunhos" opens that very draft, on its tab
    items = {p["id"]: p for p in client.get("/api/products?limit=200").json()["items"]}
    assert items[pid]["draft"] == {"id": body["id"], "status": "pending"}
    assert all(p["draft"] is None for p in items.values() if not p["has_draft"])
    assert client.post("/api/products/nope/draft").status_code == 404
