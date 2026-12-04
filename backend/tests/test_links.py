"""Copying a platform's text makes that platform's tracked link (services/links.py)."""

import json
from datetime import UTC, datetime, timedelta

from app.connectors.fixture import FixtureConnector
from app.jobs.publishing import publish_due
from app.services import bio
from app.services.drafts import approve_draft
from app.services.links import MANUAL
from app.store import catalog, drafts, posts
from tests.test_llm_api import did  # noqa: F401  (fixture)


def test_copy_makes_a_tracked_link_per_platform_and_reuses_it(client, db, did):  # noqa: F811
    wa = client.post(f"/api/drafts/{did}/links", json={"channel": "whatsapp"}).json()
    assert wa["sub_id"].startswith("wa-") and wa["sub_id"] in wa["link"]
    again = client.post(f"/api/drafts/{did}/links", json={"channel": "whatsapp"}).json()
    assert again == wa  # one manual post per draft and platform
    pin = client.post(f"/api/drafts/{did}/links", json={"channel": "pinterest"}).json()
    assert pin["sub_id"].startswith("pin-") and pin["link"] != wa["link"]
    made = posts.for_draft(db, did)
    assert {(p.channel, p.external_post_id) for p in made} == {("whatsapp", MANUAL), ("pinterest", MANUAL), ("page", MANUAL)}
    assert drafts.get(db, did).status == "pending"  # copying doesn't publish the draft


def test_own_link_is_used_everywhere_and_not_tracked(client, db, did):  # noqa: F811
    client.patch(f"/api/drafts/{did}", json={"link_override": "https://meu.link/x", "price_override": 9.9})
    copied = client.post(f"/api/drafts/{did}/links", json={"channel": "facebook"}).json()
    assert copied["link"] == "https://meu.link/x" and copied["sub_id"] is None and copied["number"]
    texts = client.get(f"/api/drafts/{did}/texts").json()
    for key in ("whatsapp", "facebook", "telegram_text"):
        assert "https://meu.link/x" in texts[key] and "[cole o link]" not in texts[key], key
    assert "R$ 9,90" in texts["whatsapp"] and "R$ 9,90" in texts["telegram_text"]
    [post] = posts.for_draft(db, did, "facebook")
    assert post.sub_id is None and post.link == "https://meu.link/x"  # recorded, but not tracked
    [page] = posts.for_draft(db, did, "page")
    assert page.sub_id is None and page.link == "https://meu.link/x"  # the page card too


def test_texts_show_the_placeholder_until_copied(client, did):  # noqa: F811
    texts = client.get(f"/api/drafts/{did}/texts").json()
    assert texts["link"] == texts["link_placeholder"] == "[cole o link]"
    assert "[cole o link]" in texts["whatsapp"] and "[cole o link]" in texts["facebook"]
    assert "<b>" not in texts["telegram_text"] and "[cole o link]" in texts["telegram_text"]


def test_copy_refuses_products_without_a_connector(client, db, did):  # noqa: F811
    p = catalog.get_product(db, drafts.get(db, did).product_id)
    p.program = "amazon"
    catalog.save_product(db, p)
    r = client.post(f"/api/drafts/{did}/links", json={"channel": "whatsapp"})
    assert r.status_code == 409 and "amazon" in r.json()["detail"]


def test_manual_posts_do_not_hold_back_the_telegram_bot(client, db, did):  # noqa: F811
    client.post(f"/api/drafts/{did}/links", json={"channel": "telegram"})  # copied by hand just now
    approve_draft(db, did, when=datetime(2026, 12, 1, 12, tzinfo=UTC))

    class Pub:
        channel_code = "tg"

        def publish(self, text, image_url, **kwargs):
            return "m1"

    now = datetime(2026, 12, 1, 15, tzinfo=UTC)
    [manual] = posts.for_draft(db, did, "telegram")
    manual.published_at = now - timedelta(minutes=1)
    posts.update(db, manual)
    assert publish_due(db, FixtureConnector(), {"telegram": Pub()}, now) == 1


def page_cards(db):
    data = json.loads(bio.items_path(db.uid).read_text(encoding="utf-8"))
    return [i.number for i in bio.items(data, "instagram", datetime.now(UTC))]


def test_a_draft_out_where_the_page_lists_nothing_gets_one_card_with_its_own_link(client, db, did):  # noqa: F811
    wa = client.post(f"/api/drafts/{did}/links", json={"channel": "whatsapp"}).json()
    [page] = posts.for_draft(db, did, "page")
    assert page.sub_id == f"pg-{page.number}" and page.sub_id in page.link and page.link != wa["link"]
    client.post(f"/api/drafts/{did}/links", json={"channel": "telegram"})
    assert len(posts.for_draft(db, did, "page")) == 1  # one card per draft
    assert page_cards(db) == [page.number]


def test_a_draft_already_on_a_page_gets_no_page_card(client, db, did):  # noqa: F811
    client.post(f"/api/drafts/{did}/links", json={"channel": "instagram"})
    client.post(f"/api/drafts/{did}/links", json={"channel": "whatsapp"})
    assert posts.for_draft(db, did, "page") == []


def _publish(db, did, external_id):  # noqa: F811
    approve_draft(db, did, when=datetime(2026, 12, 1, 12, tzinfo=UTC))

    class Pub:
        channel_code = "tg"

        def publish(self, text, image_url, **kwargs):
            return external_id

    return publish_due(db, FixtureConnector(), {"telegram": Pub()}, datetime(2026, 12, 1, 15, tzinfo=UTC))


def test_publishing_to_telegram_puts_the_draft_on_the_page(client, db, did):  # noqa: F811
    assert _publish(db, did, "m1") == 1
    [page] = posts.for_draft(db, did, "page")
    assert page.sub_id == f"pg-{page.number}"


def test_simulated_posts_put_nothing_on_the_page(client, db, did):  # noqa: F811
    assert _publish(db, did, "dry-run-abc") == 1
    assert posts.for_draft(db, did, "page") == []
