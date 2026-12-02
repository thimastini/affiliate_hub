import pytest
from sqlalchemy import select

from app.config import Settings, get_settings
from app.connectors.fixture import FixtureConnector
from app.jobs.drafting import build_drafts
from app.jobs.ingest import ingest_offers, score_products
from app.models import Draft, JobRun

SECRETS = Settings(
    shopee_app_id="APPID-SECRET-1", shopee_app_secret="S3CR3T-SHOPEE",
    telegram_bot_token="TG-TOKEN-XYZ", telegram_channel_id="@canal", publish_enabled=False,
)


@pytest.fixture
def seeded(session):
    ingest_offers(session, FixtureConnector())
    score_products(session)
    build_drafts(session, per_niche=3)
    return session


def test_overview_shape(client):
    body = client.get("/api/overview").json()
    for key in ("total", "orders", "unattributed", "by_program", "by_channel", "by_day", "top_posts", "top_products"):
        assert key in body


def test_products_list_sorted_by_score(client, seeded):
    items = client.get("/api/products?limit=5").json()["items"]
    assert len(items) == 5
    scores = [i["score"] for i in items]
    assert scores == sorted(scores, reverse=True)
    assert "commission_rate" in items[0]


def test_patch_product_pin(client, seeded):
    pid = client.get("/api/products?limit=1").json()["items"][0]["id"]
    assert client.patch(f"/api/products/{pid}", json={"pinned": True}).json()["pinned"] is True


def test_approve_assigns_slot(client, seeded):
    did = client.get("/api/drafts?status=pending").json()[0]["id"]
    body = client.post(f"/api/drafts/{did}/approve", json={}).json()
    assert body["status"] == "approved"
    assert body["scheduled_for"]


def test_cannot_edit_published_draft(client, seeded):
    d = seeded.scalar(select(Draft))
    d.status = "published"
    seeded.commit()
    assert client.patch(f"/api/drafts/{d.id}", json={"text": "x"}).status_code == 409
    assert client.post(f"/api/drafts/{d.id}/approve", json={}).status_code == 409


def test_reject_and_preview(client, seeded):
    did = client.get("/api/drafts?status=pending").json()[0]["id"]
    html = client.get(f"/api/drafts/{did}/preview").json()["html"]
    assert html.splitlines()[-1] == "#publi"
    assert client.post(f"/api/drafts/{did}/reject").json()["status"] == "rejected"


def test_settings_never_returns_secrets(client):
    client.app.dependency_overrides[get_settings] = lambda: SECRETS
    text = client.get("/api/settings").text
    for secret in ("APPID-SECRET-1", "S3CR3T-SHOPEE", "TG-TOKEN-XYZ"):
        assert secret not in text
    body = client.get("/api/settings").json()
    assert body["connectors"] == {"shopee": "configured", "telegram": "configured", "pinterest": "missing",
                                  "publish_enabled": False}


def test_invalid_cron_rejected(client):
    assert client.put("/api/settings/schedules", json={"publish_due": "nope"}).status_code == 422
    assert client.put("/api/settings/schedules", json={"publish_due": "*/10 * * * *"}).status_code == 200
    jobs = {j["name"]: j for j in client.get("/api/jobs").json()}
    assert jobs["publish_due"]["cron"] == "*/10 * * * *"


def test_unknown_job_404(client):
    assert client.put("/api/settings/schedules", json={"nope": "* * * * *"}).status_code == 422
    assert client.post("/api/jobs/nope/run").status_code == 404


def test_run_job_returns_202(client, session_factory):
    assert client.post("/api/jobs/build_drafts/run").status_code == 202
    with session_factory() as s:
        assert s.scalar(select(JobRun.job_name)) == "build_drafts"
    runs = client.get("/api/jobs/build_drafts/runs").json()
    assert runs[0]["status"] in ("running", "success")


def test_put_niches_and_posting_window(client):
    r = client.put("/api/settings/niches", json=[{"name": "Pet", "keywords": ["cama pet"], "enabled": True}])
    assert r.status_code == 200
    assert any(n["name"] == "Pet" for n in client.get("/api/settings").json()["niches"])
    r = client.put("/api/settings/posting-window", json={"start_hour": 9, "end_hour": 21, "interval_minutes": 30})
    assert r.status_code == 200
    assert client.get("/api/settings").json()["posting_window"]["start_hour"] == 9
    assert client.put("/api/settings/posting-window", json={"start_hour": 22, "end_hour": 9, "interval_minutes": 30}).status_code == 422
