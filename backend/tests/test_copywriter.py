import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.connectors.fixture import FixtureConnector
from app.jobs.drafting import build_drafts
from app.jobs.ingest import ingest_offers, latest_offer, score_products
from app.llm.openrouter import LLMError, LLMResult
from app.models import Draft, LlmCall, Product, Setting
from app.services import compose
from app.services.copywriter import llm_config, template_content, write_copy
from tests.test_llm_core import VALID

NOW = datetime(2026, 12, 1, 15, 0, tzinfo=UTC)


class FakeClient:
    """Answers per model: a dict (valid answer) or an LLMError to raise."""

    def __init__(self, answers: dict):
        self.answers, self.calls = answers, []

    def complete(self, model, messages, strict_schema=True):
        self.calls.append(model)
        answer = self.answers.get(model, LLMError("not_found", "unknown model"))
        if isinstance(answer, Exception):
            raise answer
        return LLMResult(answer, model, 900, 400, 0.0004 if ":free" not in model else 0.0, 1200)


def set_pools(session, **cfg):
    base = {"free": ["f1:free", "f2:free"], "paid": ["p1", "p2"], "free_enabled": True, "paid_enabled": True,
            "paid_daily_cap": 100}
    session.add(Setting(key="llm", value={**base, **cfg}))
    session.commit()


@pytest.fixture
def draft(session):
    ingest_offers(session, FixtureConnector())
    score_products(session)
    build_drafts(session, per_niche=1)  # writes template copy (no client) and logs it
    session.query(LlmCall).delete()
    session.commit()
    return session.scalar(select(Draft))


def calls(session):
    return [(c.model, c.pool, c.ok) for c in session.scalars(select(LlmCall).order_by(LlmCall.id))]


def test_llm_config_defaults():
    from app.llm.brief import DEFAULT_POOLS

    class S:
        def get(self, *_):
            return None

    cfg = llm_config(S())
    assert cfg["free"] == DEFAULT_POOLS["free"] and cfg["paid_daily_cap"] == 100 and cfg["paid_enabled"] is True


def test_auto_uses_first_working_free_model(session, draft):
    set_pools(session)
    client = FakeClient({"f1:free": VALID})
    assert write_copy(session, draft, client, now=NOW) == "free"
    assert draft.headline == VALID["message"]["headline"]
    assert draft.text == VALID["message"]["hook"]
    assert draft.content["meta"]["model"] == "f1:free" and draft.content["meta"]["pool"] == "free"
    assert calls(session) == [("f1:free", "free", True)]


def test_auto_falls_back_to_paid_only_after_all_free_fail(session, draft):
    set_pools(session)
    client = FakeClient({"f1:free": LLMError("rate_limit", "x"), "f2:free": LLMError("timeout", "x"), "p1": VALID})
    assert write_copy(session, draft, client, now=NOW) == "paid"
    assert calls(session) == [("f1:free", "free", False), ("f2:free", "free", False), ("p1", "paid", True)]


@pytest.mark.parametrize("cfg", [{"paid_enabled": False}, {"paid_daily_cap": 0}])
def test_paid_disabled_or_cap_reached_goes_to_template(session, draft, cfg):
    set_pools(session, **cfg)
    client = FakeClient({"p1": VALID})
    assert write_copy(session, draft, client, now=NOW) == "template"
    assert "p1" not in client.calls
    assert calls(session)[-1][1:] == ("template", False)
    assert draft.content["meta"]["pool"] == "template"


def test_invalid_output_tries_next_model(session, draft):
    set_pools(session)
    bad = json.loads(json.dumps(VALID))
    bad["message"]["hook"] = "Só R$ 10!"
    client = FakeClient({"f1:free": bad, "f2:free": VALID})
    assert write_copy(session, draft, client, now=NOW) == "free"
    first = session.scalars(select(LlmCall).order_by(LlmCall.id)).first()
    assert first.ok is False and "price" in first.error


def test_mode_free_never_uses_paid(session, draft):
    set_pools(session)
    client = FakeClient({"p1": VALID})
    from app.services.copywriter import CopyUnavailable

    with pytest.raises(CopyUnavailable):  # existing copy is kept when the chosen pool fails
        write_copy(session, draft, client, mode="free", now=NOW)
    assert not any(m.startswith("p") for m in client.calls)


def test_mode_paid_uses_only_paid(session, draft):
    set_pools(session)
    client = FakeClient({"f1:free": VALID, "p1": VALID})
    assert write_copy(session, draft, client, mode="paid", now=NOW) == "paid"
    assert client.calls == ["p1"]


def test_no_api_key_logs_template_row(session, draft):
    assert write_copy(session, draft, None, now=NOW) == "template"
    row = session.scalar(select(LlmCall))
    assert row.pool == "template" and row.error == "no api key"
    assert draft.headline and draft.content["message"]["headline"]


def test_every_attempt_logged_with_pool(session, draft):
    set_pools(session)
    client = FakeClient({})  # every model unknown
    write_copy(session, draft, client, now=NOW)
    assert [c[1] for c in calls(session)] == ["free", "free", "paid", "paid", "template"]


def test_regenerate_keeps_price_and_link_overrides(session, draft):
    set_pools(session)
    draft.price_override, draft.link_override = Decimal("19.90"), "https://s.shopee.com.br/abc"
    session.commit()
    write_copy(session, draft, FakeClient({"f1:free": VALID}), now=NOW)
    assert (draft.price_override, draft.link_override) == (Decimal("19.90"), "https://s.shopee.com.br/abc")


def test_template_content_cleans_shouting_titles():
    p = Product(title="CAMA PET DONUT NUVEM PELUCIA REDONDA | COLCHONETE", price=Decimal("64.83"), rating=4.8, sales=510)
    content = template_content(p)
    assert content["message"]["headline"] == "Cama pet donut nuvem pelucia redonda"
    big = Product(title="Kit colmeia", price=Decimal("14.9"), rating=4.9, sales=100000)
    assert template_content(big)["message"]["hook"] == "Nota 4,9 e mais de 100.000 vendidos."
    from app.llm.validate import check

    assert [e for e in check(content) if "hashtags" not in e] == []


# --- composition (disclosure pattern from the CONAR 2026 guide, pp. 8, 22, 24-25) ----

def test_telegram_message_layout_publi_last_and_no_price_date(session, draft):
    product = session.get(Product, draft.product_id)
    draft.headline, draft.text = "Kit <3 & cia", 'Tudo "no lugar"'
    draft.price_override, draft.price_set_at = Decimal("19.9"), datetime(2026, 12, 2, 15, tzinfo=UTC)
    html = compose.telegram_html(draft, product, latest_offer(session, product.id), "https://x?a=1&b=2")
    assert html.splitlines() == [
        "ACHADINHO DO DIA",  # the template's kicker, upper-cased like real deal channels
        "➡️ <b>Kit &lt;3 &amp; cia</b>",
        "Tudo &quot;no lugar&quot;",
        "",
        "✅ R$ 19,90",
        "🛒 https://x?a=1&amp;b=2",
        "",
        "#publi",
    ]
    assert "visto em" not in html and "link de afiliado" not in html


def test_captions_put_publi_at_the_end_of_the_first_sentence(session, draft):
    draft.content = {**VALID, "meta": {}}
    product = session.get(Product, draft.product_id)
    texts = compose.platform_texts(draft, product, latest_offer(session, product.id))
    assert texts["instagram"].startswith("Esse suporte resolveu meu armário 😮‍💨 Qual cantinho")  # model text first
    for key in ("instagram", "facebook", "pinterest_description", "video_caption"):
        first_line = texts[key].splitlines()[0]
        assert "#publi" in texts[key][:160], key  # inside the visible preview
        assert texts[key].count("#publi") == 1, key
    assert texts["pinterest_description"].startswith("Panela, tampa e talher cada um no seu canto. #publi")


def test_long_first_sentence_still_gets_publi_inside_the_preview():
    text = "Uma frase " + "bem " * 60 + "longa sem ponto"
    out = compose.with_publi(text)
    assert "#publi" in out[:160] and out.count("#publi") == 1


def test_whatsapp_and_video_texts(session, draft):
    draft.content = {**VALID, "meta": {}}
    draft.headline, draft.text = "Organizador *top*", "Fica _tudo_ no lugar"
    product = session.get(Product, draft.product_id)
    texts = compose.platform_texts(draft, product, latest_offer(session, product.id))
    lines = texts["whatsapp"].splitlines()
    assert lines[:2] == ["ACHADO PRA COZINHA!", "*Organizador top*"] and "_tudo_" not in texts["whatsapp"]
    assert lines[-3:] == ["🛒 [cole o link]", "", "#publi"]
    assert texts["video_hook"] == VALID["video"]["on_screen_hook"]  # no #publi on screen; the caption covers it
    assert texts["pinterest_title"] == VALID["pinterest"]["title"]
    assert "🛍️ Link no perfil" in texts["video_caption"] and "🛍️ Link na bio" in texts["instagram"]
    assert "🛒 [cole o link]" in texts["facebook"]


def test_copy_without_a_kicker_still_composes(session, draft):
    old = json.loads(json.dumps(VALID))
    del old["message"]["kicker"]  # written by the v2 brief
    draft.content = {**old, "meta": {}}
    product = session.get(Product, draft.product_id)
    html = compose.telegram_html(draft, product, latest_offer(session, product.id), "https://x")
    assert html.startswith("➡️ <b>")


def test_compose_falls_back_to_template_when_content_missing(session, draft):
    draft.content, draft.headline = None, None
    product = session.get(Product, draft.product_id)
    texts = compose.platform_texts(draft, product, latest_offer(session, product.id))
    assert texts["pinterest_title"] and "#publi" in texts["instagram"]


def test_legacy_draft_without_copy_does_not_repeat_the_title(session, draft):
    product = session.get(Product, draft.product_id)
    draft.content, draft.headline, draft.text = None, None, product.title  # a draft made before AI copy
    html = compose.telegram_html(draft, product, latest_offer(session, product.id), "https://x")
    assert html.count(product.title[:20]) <= 1
