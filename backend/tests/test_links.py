"""Copying a platform's text makes that platform's tracked link (services/links.py)."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.connectors.fixture import FixtureConnector
from app.jobs.publishing import publish_due
from app.models import Draft, Post, Product, Program
from app.services.drafts import approve_draft
from app.services.links import MANUAL
from tests.test_llm_api import did  # noqa: F401  (fixture)


def test_copy_makes_a_tracked_link_per_platform_and_reuses_it(client, session, did):  # noqa: F811
    wa = client.post(f"/api/drafts/{did}/links", json={"channel": "whatsapp"}).json()
    assert wa["sub_id"].startswith("wa-") and wa["sub_id"] in wa["link"]
    again = client.post(f"/api/drafts/{did}/links", json={"channel": "whatsapp"}).json()
    assert again == wa  # one manual post per draft and platform
    pin = client.post(f"/api/drafts/{did}/links", json={"channel": "pinterest"}).json()
    assert pin["sub_id"].startswith("pin-") and pin["link"] != wa["link"]
    posts = session.scalars(select(Post).where(Post.draft_id == did)).all()
    assert {(p.channel, p.external_post_id) for p in posts} == {("whatsapp", MANUAL), ("pinterest", MANUAL)}
    assert session.get(Draft, did).status == "pending"  # copying doesn't publish the draft


def test_own_link_is_used_everywhere_and_not_tracked(client, session, did):  # noqa: F811
    client.patch(f"/api/drafts/{did}", json={"link_override": "https://meu.link/x", "price_override": 9.9})
    copied = client.post(f"/api/drafts/{did}/links", json={"channel": "facebook"}).json()
    assert copied["link"] == "https://meu.link/x" and copied["sub_id"] is None and copied["number"]
    texts = client.get(f"/api/drafts/{did}/texts").json()
    for key in ("whatsapp", "facebook", "telegram_text"):
        assert "https://meu.link/x" in texts[key] and "[cole o link]" not in texts[key], key
    assert "R$ 9,90" in texts["whatsapp"] and "R$ 9,90" in texts["telegram_text"]
    post = session.scalar(select(Post).where(Post.draft_id == did))
    assert post.sub_id is None and post.link == "https://meu.link/x"  # recorded, but not tracked


def test_texts_show_the_placeholder_until_copied(client, did):  # noqa: F811
    texts = client.get(f"/api/drafts/{did}/texts").json()
    assert texts["link"] == texts["link_placeholder"] == "[cole o link]"
    assert "[cole o link]" in texts["whatsapp"] and "[cole o link]" in texts["facebook"]
    assert "<b>" not in texts["telegram_text"] and "[cole o link]" in texts["telegram_text"]


def test_copy_refuses_products_without_a_connector(client, session, did):  # noqa: F811
    session.add(Program(name="amazon", connector="amazon"))
    session.commit()
    p = session.get(Product, session.get(Draft, did).product_id)
    p.program_id = session.scalar(select(Program.id).where(Program.name == "amazon"))
    session.commit()
    r = client.post(f"/api/drafts/{did}/links", json={"channel": "whatsapp"})
    assert r.status_code == 409 and "amazon" in r.json()["detail"]


def test_manual_posts_do_not_hold_back_the_telegram_bot(client, session, did):  # noqa: F811
    client.post(f"/api/drafts/{did}/links", json={"channel": "telegram"})  # copied by hand just now
    approve_draft(session, did, when=datetime(2026, 12, 1, 12, tzinfo=UTC))

    class Pub:
        channel_code = "tg"

        def publish(self, text, image_url):
            return "m1"

    now = datetime(2026, 12, 1, 15, tzinfo=UTC)
    manual = session.scalar(select(Post).where(Post.external_post_id == MANUAL))
    manual.published_at = now - timedelta(minutes=1)
    session.commit()
    assert publish_due(session, FixtureConnector(), {"telegram": Pub()}, now) == 1
