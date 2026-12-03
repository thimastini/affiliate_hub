import pytest

from app.config import Settings, get_settings
from app.connectors.fixture import FixtureConnector
from app.jobs.drafting import build_drafts
from app.jobs.ingest import ingest_offers
from app.store import drafts

SECRETS = Settings(
    shopee_app_id="APPID-SECRET-1", shopee_app_secret="S3CR3T-SHOPEE",
    telegram_bot_token="TG-TOKEN-XYZ", telegram_channel_id="@canal",
)


@pytest.fixture
def seeded(client, db):
    ingest_offers(db, FixtureConnector())
    build_drafts(db)
    return db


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


def test_products_api_returns_offer_details(client, seeded):
    item = client.get("/api/products?limit=1").json()["items"][0]
    assert {"discount_rate", "shop_type", "period_end", "category_id", "subcategory_id"} <= set(item)


def test_patch_product_pin(client, seeded):
    pid = client.get("/api/products?limit=1").json()["items"][0]["id"]
    assert client.patch(f"/api/products/{pid}", json={"pinned": True}).json()["pinned"] is True


def test_approve_assigns_slot(client, seeded):
    did = client.get("/api/drafts?status=pending").json()[0]["id"]
    body = client.post(f"/api/drafts/{did}/approve", json={}).json()
    assert body["status"] == "approved"
    assert body["scheduled_for"]


def test_cannot_edit_published_draft(client, seeded):
    d = drafts.list_drafts(seeded, None)[0]
    d.status = "published"
    drafts.save(seeded, d)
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
                                  "publish_live": False}


def test_invalid_cron_rejected(client):
    assert client.put("/api/settings/schedules", json={"publish_due": "nope"}).status_code == 422
    assert client.put("/api/settings/schedules", json={"publish_due": "*/10 * * * *"}).status_code == 200
    jobs = {j["name"]: j for j in client.get("/api/jobs").json()}
    assert jobs["publish_due"]["cron"] == "*/10 * * * *"


def test_unknown_job_404(client):
    assert client.put("/api/settings/schedules", json={"nope": "* * * * *"}).status_code == 422
    assert client.post("/api/jobs/nope/run").status_code == 404


def test_run_job_returns_202(client, seeded):
    assert client.post("/api/jobs/build_drafts/run").status_code == 202
    jobs = {j["name"]: j for j in client.get("/api/jobs").json()}
    assert jobs["build_drafts"]["last_run"]["status"] == "success"
    assert client.get("/api/jobs/build_drafts/runs").json() == []  # nothing left to draft today: not kept
    assert client.post("/api/jobs/ingest_offers/run").status_code == 202  # this one saves products: kept
    assert client.get("/api/jobs/ingest_offers/runs").json()[0]["message"].endswith("products saved")


def test_listing_jobs_reads_no_documents(client, db, monkeypatch):
    client.post("/api/jobs/publish_due/run")
    monkeypatch.setattr(db.client, "collection", lambda *a, **k: (_ for _ in ()).throw(AssertionError("read")))
    jobs = {j["name"]: j for j in client.get("/api/jobs").json()}
    assert jobs["publish_due"]["last_run"]["message"] == "0 posts published"


def test_drafts_per_day_is_capped_between_1_and_30(client):
    assert client.put("/api/settings/drafts-per-day", json={"value": 0}).status_code == 422
    assert client.put("/api/settings/drafts-per-day", json={"value": 31}).status_code == 422
    assert client.put("/api/settings/drafts-per-day", json={"value": 30}).status_code == 200
    assert client.get("/api/settings").json()["drafts_per_day"] == 30


def test_music_moods_and_posting_window(client):
    moods = client.get("/api/settings").json()["moods"]
    assert {"value": "bossa", "label": "Bossa nova"} in moods and len(moods) == 20
    assert [m["label"] for m in moods][:3] == ["8-bit", "Bossa nova", "Disco"]  # in alphabetical order
    r = client.put("/api/settings/posting-window", json={"start_hour": 9, "end_hour": 21, "interval_minutes": 30})
    assert r.status_code == 200
    assert client.get("/api/settings").json()["posting_window"]["start_hour"] == 9
    assert client.put("/api/settings/posting-window", json={"start_hour": 22, "end_hour": 9, "interval_minutes": 30}).status_code == 422
