import unicodedata
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.config import Settings, get_settings
from app.connectors.fixture import FixtureConnector
from app.jobs.drafting import build_drafts
from app.jobs.ingest import ingest_offers
from app.store import catalog, drafts, posts
from app.services import bio
from app.store.records import Conversion, Draft, Post, Product
from app.timeutil import SP, now_utc

SECRETS = Settings(
    shopee_app_id="APPID-SECRET-1", shopee_app_secret="S3CR3T-SHOPEE",
    telegram_bot_token="TG-TOKEN-XYZ",
)


@pytest.fixture
def seeded(client, db):
    ingest_offers(db, FixtureConnector())
    build_drafts(db)
    return db


def test_counts_for_the_sidebar(client, db):
    for pid in ("fixture_a", "fixture_b"):
        catalog.save_product(db, Product(id=pid, program="fixture", external_id=pid, title="x", url="https://x",
                                         category_id="100636"))
    posts.create(db, Post(number=0, draft_id="d1", channel="telegram"))
    posts.create(db, Post(number=0, draft_id="d2", channel="telegram", published_at=now_utc() - timedelta(days=2)))
    for status in ("pending", "pending", "failed", "approved"):
        drafts.save(db, Draft(id="", product_id="fixture_a", channel="telegram", text="x", status=status))
    assert client.get("/api/counts").json() == {"drafts_pending": 2, "drafts_failed": 1, "products": 2, "posts_today": 1,
                                                "next_post_at": None}


def test_link_page_cards_are_not_counted_as_posts(client, db):
    for channel in ("telegram", "page"):  # the page's card for that same Telegram post
        posts.create(db, Post(number=0, draft_id="d1", channel=channel, external_post_id="m1"))
    assert client.get("/api/counts").json()["posts_today"] == 1
    assert client.get("/api/overview").json()["posts"] == 1


def test_counts_next_post_is_the_soonest_approved_draft(client, db):
    assert client.get("/api/counts").json()["next_post_at"] is None
    soon, later = now_utc() + timedelta(hours=1), now_utc() + timedelta(hours=3)
    for status, when in (("approved", later), ("approved", soon), ("pending", now_utc()), ("approved", None)):
        drafts.save(db, Draft(id="", product_id="p", channel="telegram", text="x", status=status, scheduled_for=when))
    assert datetime.fromisoformat(client.get("/api/counts").json()["next_post_at"]) == soon


def test_overview_shape(client):
    body = client.get("/api/overview").json()
    for key in ("total", "confirmed", "pending", "orders", "unattributed", "posts", "previous_total",
                "by_program", "by_channel", "by_day", "top_posts", "top_products"):
        assert key in body


def conv(db, order, commission, when, sub_id=None, channel=None):
    posts.save_conversion(db, Conversion(
        id="", program="shopee", external_order_id=order, sub_id=sub_id, order_value=Decimal("50"),
        commission=Decimal(commission), status="completed", ordered_at=when, channel=channel))


def test_overview_compares_with_the_previous_period(client, db):
    conv(db, "A", "4.00", datetime(2026, 11, 15, 12, tzinfo=SP))
    conv(db, "B", "2.00", datetime(2026, 10, 20, 12, tzinfo=SP))  # inside 2026-10-02..2026-10-31
    conv(db, "C", "9.00", datetime(2026, 10, 1, 12, tzinfo=SP))  # before the previous period
    body = client.get("/api/overview?start=2026-11-01&end=2026-11-30").json()
    assert Decimal(body["total"]) == Decimal("4.00")
    assert Decimal(body["previous_total"]) == Decimal("2.00")


def test_overview_compares_up_to_the_same_time_of_day(client, db, monkeypatch):
    """Today is only half over: the period before is cut at the same hour, not at its last midnight."""
    monkeypatch.setattr("app.api.overview.now_utc", lambda: datetime(2026, 11, 30, 12, tzinfo=SP).astimezone(UTC))
    conv(db, "A", "2.00", datetime(2026, 10, 31, 10, tzinfo=SP))  # before 12:00 on the matching day: counts
    conv(db, "B", "9.00", datetime(2026, 10, 31, 18, tzinfo=SP))  # after it: not yet comparable
    body = client.get("/api/overview?start=2026-11-01&end=2026-11-30").json()
    assert Decimal(body["previous_total"]) == Decimal("2.00")


def test_overview_reads_no_clicks_without_top_posts(client, db, monkeypatch):
    monkeypatch.setattr(bio, "clicks", lambda db: (_ for _ in ()).throw(AssertionError("read the click log")))
    assert client.get("/api/overview").status_code == 200


def test_overview_counts_posts_in_the_period(client, db):
    for when in (datetime(2026, 11, 30, 23, 30, tzinfo=SP), datetime(2026, 11, 1, 0, 5, tzinfo=SP),
                 datetime(2026, 12, 1, 0, 10, tzinfo=SP), datetime(2026, 10, 31, 23, 50, tzinfo=SP)):
        posts.create(db, Post(number=0, draft_id="d", channel="telegram", published_at=when))
    assert client.get("/api/overview?start=2026-11-01&end=2026-11-30").json()["posts"] == 2


def test_overview_posts_skip_fixture_unless_asked(client, db):
    when = datetime(2026, 11, 10, 12, tzinfo=SP)
    posts.create(db, Post(number=0, draft_id="d", channel="telegram", published_at=when))
    posts.create(db, Post(number=0, draft_id="e", channel="telegram", published_at=when, program="fixture"))
    # test mode with real products: the post keeps program "shopee" but was only simulated
    posts.create(db, Post(number=0, draft_id="f", channel="telegram", published_at=when, external_post_id="dry-run-abc"))
    url = "/api/overview?start=2026-11-01&end=2026-11-30"
    assert client.get(url).json()["posts"] == 1
    assert client.get(url + "&include_fixture=true").json()["posts"] == 3


def test_overview_adds_clicks_only_when_there_are_any(client, db, monkeypatch):
    when = datetime(2026, 11, 10, 12, tzinfo=SP)
    conv(db, "A", "3.00", when, sub_id="ig-1000", channel="instagram")
    conv(db, "B", "2.00", when, sub_id="tk-1001", channel="tiktok")
    conv(db, "C", "1.00", when, sub_id="tg-1002", channel="telegram")  # not on the link page: never has clicks
    url = "/api/overview?start=2026-11-01&end=2026-11-30"
    monkeypatch.setattr(bio, "clicks", lambda db: {})
    assert all("clicks" not in p for p in client.get(url).json()["top_posts"])
    monkeypatch.setattr(bio, "clicks", lambda db: {1000: 7})
    assert {p["post_id"]: p.get("clicks") for p in client.get(url).json()["top_posts"]} == {1000: 7, 1001: 0, 1002: None}


def test_products_list_sorted_by_score(client, seeded):
    items = client.get("/api/products?limit=5").json()["items"]
    assert len(items) == 5
    scores = [i["score"] for i in items]
    assert scores == sorted(scores, reverse=True)
    assert "commission_rate" in items[0]


def test_products_api_returns_offer_details(client, seeded):
    item = client.get("/api/products?limit=1").json()["items"][0]
    assert {"discount_rate", "shop_type", "period_end", "category_id", "subcategory_id"} <= set(item)


def test_products_say_when_they_last_really_went_out(client, db, seeded):
    a, b, c = [i["id"] for i in client.get("/api/products?limit=3").json()["items"]]
    for pid, ext, day in ((a, "m1", 1), (a, "manual", 3), (b, "dry-run-x", 2)):
        posts.create(db, Post(number=0, draft_id="d", channel="telegram", external_post_id=ext,
                              published_at=datetime(2026, 12, day, 12, tzinfo=UTC), product_id=pid))
    got = {i["id"]: i["published_at"] for i in client.get("/api/products?limit=3").json()["items"]}
    assert got == {a: "2026-12-03T12:00:00+00:00", b: None, c: None}  # a simulated post isn't one


def test_publish_now_sends_a_scheduled_draft_and_logs_the_run(client, seeded, monkeypatch):
    from app import scheduler

    sent = []

    class Pub:
        channel_code = "tg"

        def publish(self, text, image_url, **kwargs):
            sent.append(text)
            return "m1"

    monkeypatch.setattr(scheduler, "make_context", lambda s, db: scheduler.JobContext(
        connector=FixtureConnector(), make_publishers=lambda: {"telegram": Pub()}))
    did = client.get("/api/drafts?status=pending").json()[0]["id"]
    assert client.post(f"/api/drafts/{did}/publish-now").status_code == 409  # not scheduled yet
    client.post(f"/api/drafts/{did}/approve", json={})
    r = client.post(f"/api/drafts/{did}/publish-now")
    assert r.status_code == 200, r.text
    assert r.json()["draft"]["status"] == "published" and r.json()["sent"] == 1 and len(sent) == 1
    assert client.get("/api/jobs/publish_due/runs").json()[0]["message"] == "1 posts published"


def test_publish_now_says_when_no_channel_was_ready(client, seeded):  # no channel connected: nothing goes out
    did = client.get("/api/drafts?status=pending").json()[0]["id"]
    client.post(f"/api/drafts/{did}/approve", json={})
    body = client.post(f"/api/drafts/{did}/publish-now").json()
    assert body["sent"] == 0 and body["draft"]["status"] == "approved"  # still scheduled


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
    assert body["connectors"] == {"shopee": "configured", "telegram": "missing", "pinterest": "missing",
                                  "publish_live": False, "on": {"shopee": False, "telegram": False}}
    # a bot token alone isn't a channel; a new account's switches start off


def test_telegram_counts_as_set_up_only_with_the_persons_own_channel(client, db):
    from app.services import telegram
    from app.store.users import put_setting

    client.app.dependency_overrides[get_settings] = lambda: SECRETS
    put_setting(db, telegram.KEY, {"chat_id": "-1001"})
    assert client.get("/api/settings").json()["connectors"]["telegram"] == "configured"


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
    client.put("/api/integrations/shopee", json={"enabled": True})  # new accounts start with it off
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


@pytest.fixture
def shopee_list(db):
    from app.store import categories
    from app.store.records import ShopeeCategory

    categories.seed_shared_if_empty(db.client)
    categories.save_shared(db.client, [
        ShopeeCategory(id="100800", level=2, parent="100631", name_en="Pet Food", name_pt="Alimentação Pet"),
        ShopeeCategory(id="100801", level=2, parent="100631"),  # met in a search, no name yet
        ShopeeCategory(id="100642", level=1, name_en="Tickets", name_pt="Ingressos e Vouchers",
                       gone_since=datetime(2026, 12, 1, tzinfo=UTC)),
    ])
    return db


def test_put_then_get_categories_round_trips(client, shopee_list):
    body = [{"id": "100631", "enabled": True, "subcategories": ["100800"], "keywords": [" cama pet ", ""],
             "mood": "synthwave"}, {"id": "100636", "enabled": False, "subcategories": [], "keywords": []}]
    r = client.put("/api/settings/categories", json=body)
    assert r.status_code == 200
    got = {c["id"]: c for c in client.get("/api/settings").json()["categories"]}
    assert got == {c["id"]: c for c in r.json()}
    pets = got["100631"]
    assert (pets["name"], pets["keywords"], pets["mood"]) == ("Animais Domésticos", ["cama pet"], "synthwave")
    assert pets["subcategories"] == [{"id": "100800", "name": "Alimentação Pet"}]
    assert got["100636"]["enabled"] is False and got["100636"]["mood"]  # the default for its name


@pytest.mark.parametrize("body", [
    [{"id": "999999", "enabled": True, "subcategories": [], "keywords": []}],  # not Shopee's
    [{"id": "100800", "enabled": True, "subcategories": [], "keywords": []}],  # a subcategory, not a category
    [{"id": "100631", "enabled": True, "subcategories": [], "keywords": []}] * 2,  # twice
    [{"id": "100636", "enabled": True, "subcategories": ["100800"], "keywords": []}],  # under another category
    [{"id": "100631", "enabled": True, "subcategories": [], "keywords": [], "mood": "heavy metal"}],
    [{"id": "../x", "enabled": True, "subcategories": [], "keywords": []}],
])
def test_put_categories_rejects_unknown_duplicate_and_misplaced_ids(client, shopee_list, body):
    before = client.get("/api/settings").json()["categories"]
    assert client.put("/api/settings/categories", json=body).status_code == 422
    assert client.get("/api/settings").json()["categories"] == before


def test_categories_list_hides_unnamed_subcategories_and_marks_gone(client, shopee_list):
    found = {c["id"]: c for c in client.get("/api/categories").json()}
    assert len(found) == 30 and found["100642"]["gone"] is True and found["100631"]["gone"] is False
    kids = found["100631"]["children"]
    assert {"id": "100800", "name": "Alimentação Pet"} in kids and all(k["id"] != "100801" for k in kids)
    names = [c["name"] for c in found.values()]
    fold = lambda n: unicodedata.normalize("NFKD", n).encode("ascii", "ignore").decode().lower()  # Áudio by the As
    assert names == sorted(names, key=fold)


def test_products_filter_by_category(client, db):
    from app.store import catalog
    from app.store.records import Product

    for pid, cat in (("a", "100636"), ("b", "100631")):
        catalog.save_product(db, Product(id=f"fixture_{pid}", program="fixture", external_id=pid, title=pid,
                                         url="https://x", category_id=cat, score=0.5))
    items = client.get("/api/products?category_id=100631").json()["items"]
    assert [i["id"] for i in items] == ["fixture_b"]


def test_settings_reads_the_shared_category_list_once(client, shopee_list, monkeypatch):
    from app.store import categories

    reads = []
    real = categories.shared
    monkeypatch.setattr(categories, "shared", lambda c: reads.append(1) or real(c))
    assert client.get("/api/settings").status_code == 200
    assert len(reads) == 1


def test_put_categories_rejects_a_very_long_keyword(client, shopee_list):
    before = client.get("/api/settings").json()["categories"]
    assert client.put("/api/settings/categories", json=[{"id": "100636", "keywords": ["x" * 81]}]).status_code == 422
    assert client.get("/api/settings").json()["categories"] == before


def test_categories_list_carries_each_ones_top_subcategories(client, shopee_list, monkeypatch):
    from app.store import categories

    monkeypatch.setattr(categories, "TOP", {"100631": ["100800", "100801", "999"]})
    pets = next(c for c in client.get("/api/categories").json() if c["id"] == "100631")
    assert pets["top"] == ["100800"]  # only named, live subcategories: the unnamed and unknown ones are left out
    beauty = next(c for c in client.get("/api/categories").json() if c["id"] == "100630")
    assert beauty["top"] == []


def test_a_runs_log_is_served_to_its_owner_only(client, db, monkeypatch):
    import logging

    from app import scheduler as sched
    from app.store import Db, jobs
    from app.store.records import JobRun

    def job(db, ctx):
        logging.getLogger("app.x").info("hello")
        return "1 products saved"

    monkeypatch.setitem(sched.JOBS, "ingest_offers", sched.JobSpec("ingest_offers", job, sched.JOBS["ingest_offers"].default_cron))
    client.post("/api/jobs/ingest_offers/run")
    (run,) = client.get("/api/jobs/ingest_offers/runs").json()
    got = client.get(f"/api/jobs/ingest_offers/runs/{run['id']}/log").json()
    assert got["status"] == "success" and [line["msg"] for line in got["lines"]] == ["hello"]
    client.post("/api/jobs/build_drafts/run")  # did nothing: not in the history, but still the last run
    last = {j["name"]: j for j in client.get("/api/jobs").json()}["build_drafts"]["last_run"]
    assert client.get(f"/api/jobs/build_drafts/runs/{last['id']}/log").status_code == 200
    jobs.add_history(Db(db.client, "someone-else"), JobRun(id="theirs", job_name="ingest_offers", status="success",
                                                          log=[{"t": 0, "level": "info", "msg": "private"}]))
    assert client.get("/api/jobs/ingest_offers/runs/theirs/log").status_code == 404
    assert client.get("/api/jobs/ingest_offers/runs/nope/log").status_code == 404


def test_a_run_in_progress_leads_the_history(client, db, monkeypatch):
    from app import scheduler as sched
    from app.store.records import JobRun

    monkeypatch.setitem(sched.STATUS, (db.uid, "ingest_offers"), JobRun(id="live", job_name="ingest_offers"))
    assert client.get("/api/jobs/ingest_offers/runs").json()[0]["id"] == "live"
