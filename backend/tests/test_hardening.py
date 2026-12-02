"""Smaller safeguards from the whole-change review: shared keys, ids, cached search, repeated reads."""

import threading
import time
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.config import Settings, get_settings
from app.connectors.fixture import FixtureConnector
from app.store import Db, catalog, drafts, posts
from app.store.records import Draft, Niche, Post, Product
from app.store.users import ensure_user

NOW = datetime(2026, 12, 2, 15, tzinfo=UTC)
KEYS = dict(shopee_app_id="id", shopee_app_secret="secret", telegram_bot_token="t", telegram_channel_id="c")


def test_shared_keys_are_only_the_first_persons(person, monkeypatch):
    """Phase 1 has one set of Shopee/Telegram keys: a second person must never post or import with them."""
    from app.scheduler import make_context

    monkeypatch.setattr(get_settings(), "allowed_emails", "u1@example.com,u2@example.com")
    other = Db(person.client, "u2")
    ensure_user(person.client, "u2", "u2@example.com", "Two")
    settings = Settings(**KEYS)
    assert not isinstance(make_context(settings, person).connector, FixtureConnector)
    assert "telegram" in make_context(settings, person).publishers
    assert isinstance(make_context(settings, other).connector, FixtureConnector)
    assert "telegram" not in make_context(settings, other).publishers


def test_product_search_is_read_once_a_minute(db, monkeypatch):
    catalog.save_product(db, Product(id="shopee_1", program="shopee", external_id="1", title="Fone azul", url="u",
                                     price=Decimal(1)))
    assert catalog.list_products(db, q="fone")[0] == 1
    catalog.save_product(db, Product(id="shopee_2", program="shopee", external_id="2", title="Fone preto", url="u",
                                     price=Decimal(2)))
    assert catalog.list_products(db, q="fone")[0] == 2  # a saved product clears the cache

    def no_reads(*a, **k):
        raise AssertionError("searched the database again")

    monkeypatch.setattr(db, "col", no_reads)
    assert catalog.list_products(db, q="preto")[0] == 1


def test_cleanup_skips_shared_drafts_without_reading_their_posts(db, monkeypatch):
    from app.jobs.retention import cleanup

    d = drafts.save(db, Draft(id="", product_id="fixture_x", channel="telegram", text="t", status="expired",
                              created_at=NOW - timedelta(days=200)))
    posts.create(db, Post(number=0, draft_id=d.id, channel="whatsapp"))
    assert drafts.get(db, d.id).shared is True
    monkeypatch.setattr(posts, "for_draft", lambda *a, **k: pytest.fail("read the posts of a kept draft"))
    assert cleanup(db, NOW) == 0


def test_publishing_outside_the_window_reads_no_logins(person, monkeypatch):
    from app.scheduler import JobContext, _publish
    from app.store.users import put_setting

    put_setting(person, "posting_window", {"start_hour": 9, "end_hour": 10, "interval_minutes": 30})
    drafts.save(person, Draft(id="", product_id="fixture_x", channel="telegram", text="t", status="approved",
                              scheduled_for=NOW - timedelta(days=1)))
    monkeypatch.setattr("app.scheduler.now_utc", lambda: datetime(2026, 12, 2, 3, tzinfo=UTC))  # 00:00 in SP
    ctx = JobContext(connector=FixtureConnector(), make_publishers=lambda: pytest.fail("built the publishers"))
    assert _publish(person, ctx) == "0 posts published"


@pytest.mark.parametrize("bad", ["__x__", "x.y"])  # "." and ".." never reach the app: URLs are normalized
def test_odd_ids_are_not_found_not_errors(client, bad):
    assert client.get(f"/api/drafts/{bad}/texts").status_code == 404
    assert client.patch(f"/api/products/{bad}", json={"pinned": True}).status_code == 404


def test_niches_need_plain_ids_and_a_sane_count(client):
    assert client.put("/api/settings/niches", json=[{"id": "__x__", "name": "A", "keywords": []}]).status_code == 422
    many = [{"name": f"N{i}", "keywords": []} for i in range(51)]
    assert client.put("/api/settings/niches", json=many).status_code == 422


def test_a_draft_whose_product_is_gone_is_404_not_500(client, db):
    from tests.helpers import seeded_draft

    d = seeded_draft(db)
    db.col("products").document(d.product_id).delete()
    assert client.post(f"/api/drafts/{d.id}/reject").status_code == 404


def test_a_link_page_failure_never_fails_a_draft_edit(client, db, monkeypatch):
    from app.services import bio
    from tests.helpers import seeded_draft

    d = seeded_draft(db)
    monkeypatch.setattr(bio, "_edit", lambda *a, **k: (_ for _ in ()).throw(OSError("disk full")))
    assert client.patch(f"/api/drafts/{d.id}", json={"headline": "Novo"}).status_code == 200


def test_shutdown_waits_for_a_run_started_by_hand():
    from app.api.jobs import _thread, wait_for_runs

    done = []
    _thread(lambda: (time.sleep(0.2), done.append(1)))
    wait_for_runs(timeout=5)
    assert done == [1]


def test_signing_in_twice_at_once_makes_one_set_of_niches(fs):
    threads = [threading.Thread(target=ensure_user, args=(fs, "twin", "t@example.com", "T")) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    niches = catalog.niches(Db(fs, "twin"))
    assert len(niches) == 16  # the Shopee affiliate categories, once each


def test_a_new_person_starts_with_the_shopee_categories(fs):
    ensure_user(fs, "new", "n@example.com", "N")
    niches = {n.name: n for n in catalog.niches(Db(fs, "new"))}
    assert {"Acessórios de Moda", "Celulares e Dispositivos", "Peças e Acessórios para Veículos", "Beleza"} <= set(niches)
    assert all(n.enabled and len(n.keywords) == 2 for n in niches.values())


def test_abandoned_connect_attempts_are_cleaned_up(person):
    from app.jobs.retention import cleanup
    from app.store.users import put_oauth_state

    put_oauth_state(person.client, "fresh", person.uid, "youtube")
    person.client.collection("oauthStates").document("old").set(
        {"uid": person.uid, "provider": "youtube", "at": NOW.timestamp() - 2 * 86400})
    assert cleanup(person, NOW) == 1
    assert [d.id for d in person.client.collection("oauthStates").list_documents()] == ["fresh"]
