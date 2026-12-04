from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.config import Settings
from app.connectors.fixture import FixtureConnector
from app.jobs.drafting import build_drafts
from app.jobs.ingest import ingest_offers
from app.jobs.publishing import publish_due
from app.llm.openrouter import LLMError
from app.scheduler import make_context
from app.services.drafts import approve_draft
from app.store import drafts, posts
from app.store.users import update_user
from tests.helpers import llm_rows, set_pools
from tests.test_copywriter import FakeClient
from tests.test_llm_core import VALID

NOW = datetime(2026, 12, 1, 13, 0, tzinfo=UTC)  # 10:00 São Paulo


class Pub:
    channel, channel_code = "telegram", "tg"

    def __init__(self):
        self.sent = []

    def publish(self, text, image_url, **kwargs):
        self.sent.append(text)
        return "m1"


class LinkSpy(FixtureConnector):
    def __init__(self):
        super().__init__()
        self.calls = 0

    def make_link(self, url, sub_ids):
        self.calls += 1
        return super().make_link(url, sub_ids)


def seeded(person, per_day=5):
    update_user(person, {"drafts_per_day": per_day})
    ingest_offers(person, FixtureConnector())


def test_build_drafts_writes_copy_for_new_drafts_only(person):
    seeded(person)
    set_pools(person)
    client = FakeClient({"f1:free": VALID})
    update_user(person, {"drafts_per_day": 2})
    assert build_drafts(person, llm=client) == 2
    assert all(d.content and d.headline for d in drafts.list_drafts(person, None))
    assert len(llm_rows(person)) == 2
    update_user(person, {"drafts_per_day": 4})
    build_drafts(person, llm=client)
    assert len(llm_rows(person)) == 4  # only the 2 new drafts


def test_build_drafts_survives_all_models_failing(person):
    seeded(person)
    set_pools(person, paid_enabled=False)
    client = FakeClient({"f1:free": LLMError("rate_limit", "x"), "f2:free": LLMError("rate_limit", "x")})
    update_user(person, {"drafts_per_day": 3})
    assert build_drafts(person, llm=client) == 3
    assert {d.content["meta"]["pool"] for d in drafts.list_drafts(person, None)} == {"template"}


def approved_draft(person, **overrides):
    seeded(person, per_day=1)
    build_drafts(person)
    d = drafts.list_drafts(person, None)[0]
    for k, v in overrides.items():
        setattr(d, k, v)
    drafts.save(person, d)
    approve_draft(person, d.id, when=NOW - timedelta(minutes=5))
    return d


def test_publish_uses_link_override_without_make_link(person):
    approved_draft(person, link_override="https://meu.link/abc")
    conn, pub = LinkSpy(), Pub()
    assert publish_due(person, conn, {"telegram": pub}, NOW) == 1
    assert conn.calls == 0
    assert "🛒 https://meu.link/abc" in pub.sent[0]
    assert [p.link for p in posts.recent(person, None, 10)] == ["https://meu.link/abc"] * 2  # the page card's too


def test_publish_uses_compose_and_override_price(person):
    approved_draft(person, price_override=Decimal("19.9"), price_set_at=NOW, headline="Meu título", text="Meu texto")
    pub = Pub()
    publish_due(person, FixtureConnector(), {"telegram": pub}, NOW)
    msg = pub.sent[0]
    assert msg.splitlines()[-1] == "#publi"
    assert "➡️ <b>Meu título</b>" in msg and "Meu texto" in msg
    assert "✅ R$ 19,90" in msg and "visto em" not in msg


def test_publish_without_content_uses_template_copy(person):
    approved_draft(person, content=None, headline=None)
    pub = Pub()
    assert publish_due(person, FixtureConnector(), {"telegram": pub}, NOW) == 1
    assert "➡️ <b>" in pub.sent[0]


def test_make_context_builds_llm_client_only_with_key():
    assert make_context(Settings(openrouter_api_key=None)).llm is None
    assert make_context(Settings(openrouter_api_key="k")).llm is not None
