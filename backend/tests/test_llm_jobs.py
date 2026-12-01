from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select

from app.config import Settings
from app.connectors.fixture import FixtureConnector
from app.jobs.drafting import build_drafts
from app.jobs.ingest import ingest_offers, score_products
from app.jobs.publishing import publish_due
from app.llm.openrouter import LLMError
from app.models import Draft, LlmCall, Offer, Post
from app.scheduler import make_context
from app.services.drafts import approve_draft
from tests.test_copywriter import FakeClient, set_pools
from tests.test_llm_core import VALID

NOW = datetime(2026, 12, 1, 13, 0, tzinfo=UTC)  # 10:00 São Paulo


class Pub:
    channel, channel_code = "telegram", "tg"

    def __init__(self):
        self.sent = []

    def publish(self, text, image_url):
        self.sent.append(text)
        return "m1"


class LinkSpy(FixtureConnector):
    def __init__(self):
        super().__init__()
        self.calls = 0

    def make_link(self, url, sub_ids):
        self.calls += 1
        return super().make_link(url, sub_ids)


def seeded(session):
    ingest_offers(session, FixtureConnector())
    score_products(session)


def test_build_drafts_writes_copy_for_new_drafts_only(session):
    seeded(session)
    set_pools(session)
    client = FakeClient({"f1:free": VALID})
    assert build_drafts(session, per_niche=2, llm=client) == 2
    assert all(d.content and d.headline for d in session.scalars(select(Draft)))
    assert session.scalar(select(func.count(LlmCall.id))) == 2
    build_drafts(session, per_niche=2, llm=client)
    assert session.scalar(select(func.count(LlmCall.id))) == 4  # only the 2 new drafts


def test_build_drafts_survives_all_models_failing(session):
    seeded(session)
    set_pools(session, paid_enabled=False)
    client = FakeClient({"f1:free": LLMError("rate_limit", "x"), "f2:free": LLMError("rate_limit", "x")})
    assert build_drafts(session, per_niche=3, llm=client) == 3
    assert {d.content["meta"]["pool"] for d in session.scalars(select(Draft))} == {"template"}


def approved_draft(session, **overrides):
    seeded(session)
    build_drafts(session, per_niche=1)
    d = session.scalar(select(Draft))
    for k, v in overrides.items():
        setattr(d, k, v)
    for o in session.scalars(select(Offer)):
        o.seen_at = NOW - timedelta(hours=1)
    session.commit()
    approve_draft(session, d.id, when=NOW - timedelta(minutes=5))
    return d


def test_publish_uses_link_override_without_make_link(session):
    approved_draft(session, link_override="https://meu.link/abc")
    conn, pub = LinkSpy(), Pub()
    assert publish_due(session, conn, {"telegram": pub}, NOW) == 1
    assert conn.calls == 0
    assert "🛒 https://meu.link/abc" in pub.sent[0]
    assert session.scalar(select(Post.link)) == "https://meu.link/abc"


def test_publish_uses_compose_and_override_price(session):
    approved_draft(session, price_override=Decimal("19.9"), price_set_at=NOW, headline="Meu título", text="Meu texto")
    pub = Pub()
    publish_due(session, FixtureConnector(), {"telegram": pub}, NOW)
    msg = pub.sent[0]
    assert msg.startswith("#publi | link de afiliado Shopee")
    assert "➡️ <b>Meu título</b>" in msg and "Meu texto" in msg
    assert "✅ R$ 19,90 (preço visto em 01/12)" in msg


def test_publish_without_content_uses_template_copy(session):
    approved_draft(session, content=None, headline=None)
    pub = Pub()
    assert publish_due(session, FixtureConnector(), {"telegram": pub}, NOW) == 1
    assert "➡️ <b>" in pub.sent[0]


def test_make_context_builds_llm_client_only_with_key():
    assert make_context(Settings(openrouter_api_key=None)).llm is None
    assert make_context(Settings(openrouter_api_key="k")).llm is not None
