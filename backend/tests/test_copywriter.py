import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from app.llm.openrouter import LLMError, LLMResult
from app.services import compose
from app.store import catalog, drafts
from app.store.records import Product
from app.services.copywriter import llm_config, template_content, write_copy
from tests.helpers import llm_rows, seeded_draft, set_pools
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


@pytest.fixture
def draft(person):
    return seeded_draft(person)


def calls(db):
    return [(c.model, c.pool, c.ok) for c in llm_rows(db)]


def test_llm_config_defaults(person):
    from app.llm.brief import DEFAULT_POOLS

    cfg = llm_config(person)
    assert cfg["free"] == DEFAULT_POOLS["free"] and cfg["paid_daily_cap"] == 100 and cfg["paid_enabled"] is True


def test_auto_uses_first_working_free_model(db, draft):
    set_pools(db)
    client = FakeClient({"f1:free": VALID})
    assert write_copy(db, draft, client, now=NOW) == "free"
    assert draft.headline == VALID["message"]["headline"]
    assert draft.text == VALID["message"]["hook"]
    assert draft.content["meta"]["model"] == "f1:free" and draft.content["meta"]["pool"] == "free"
    assert calls(db) == [("f1:free", "free", True)]


def test_auto_falls_back_to_paid_only_after_all_free_fail(db, draft):
    set_pools(db)
    client = FakeClient({"f1:free": LLMError("rate_limit", "x"), "f2:free": LLMError("timeout", "x"), "p1": VALID})
    assert write_copy(db, draft, client, now=NOW) == "paid"
    assert calls(db) == [("f1:free", "free", False), ("f2:free", "free", False), ("p1", "paid", True)]


@pytest.mark.parametrize("cfg", [{"paid_enabled": False}, {"paid_daily_cap": 0}])
def test_paid_disabled_or_cap_reached_goes_to_template(db, draft, cfg):
    set_pools(db, **cfg)
    client = FakeClient({"p1": VALID})
    assert write_copy(db, draft, client, now=NOW) == "template"
    assert "p1" not in client.calls
    assert ("template", False) in [c[1:] for c in calls(db)]  # calls in the same clock tick can tie on time
    assert draft.content["meta"]["pool"] == "template"


def test_invalid_output_tries_next_model(db, draft):
    set_pools(db)
    bad = json.loads(json.dumps(VALID))
    bad["message"]["hook"] = "Só R$ 10!"
    client = FakeClient({"f1:free": bad, "f2:free": VALID})
    assert write_copy(db, draft, client, now=NOW) == "free"
    first = llm_rows(db)[0]
    assert first.ok is False and "price" in first.error
    assert first.billed  # an answer that failed the checks was still paid for


def test_mode_free_never_uses_paid(db, draft):
    set_pools(db)
    client = FakeClient({"p1": VALID})
    from app.services.copywriter import CopyUnavailable

    with pytest.raises(CopyUnavailable):  # existing copy is kept when the chosen pool fails
        write_copy(db, draft, client, mode="free", now=NOW)
    assert not any(m.startswith("p") for m in client.calls)


def test_mode_paid_uses_only_paid(db, draft):
    set_pools(db)
    client = FakeClient({"f1:free": VALID, "p1": VALID})
    assert write_copy(db, draft, client, mode="paid", now=NOW) == "paid"
    assert client.calls == ["p1"]


def test_no_api_key_logs_template_row(db, draft):
    assert write_copy(db, draft, None, now=NOW) == "template"
    row = llm_rows(db)[0]
    assert row.pool == "template" and row.error == "no api key"
    assert draft.headline and draft.content["message"]["headline"]


def test_every_attempt_logged_with_pool(db, draft):
    set_pools(db)
    client = FakeClient({})  # every model unknown
    write_copy(db, draft, client, now=NOW)
    # sorted: calls made within one clock tick share a timestamp, so their stored order can tie (Windows)
    assert sorted(c[1] for c in calls(db)) == ["free", "free", "paid", "paid", "template"]
    assert not any(c.billed for c in llm_rows(db))  # unknown models answer nothing, so nothing is billed


def test_regenerate_keeps_price_and_link_overrides(db, draft):
    set_pools(db)
    draft.price_override, draft.link_override = Decimal("19.90"), "https://s.shopee.com.br/abc"
    drafts.save(db, draft)
    write_copy(db, draft, FakeClient({"f1:free": VALID}), now=NOW)
    assert (draft.price_override, draft.link_override) == (Decimal("19.90"), "https://s.shopee.com.br/abc")


def test_template_content_cleans_shouting_titles():
    p = Product(id="x", program="fixture", external_id="x", url="https://x", title="CAMA PET DONUT NUVEM PELUCIA REDONDA | COLCHONETE", price=Decimal("64.83"), rating=4.8, sales=510)
    content = template_content(p)
    assert content["message"]["headline"] == "Cama pet donut nuvem pelucia redonda"
    big = Product(id="y", program="fixture", external_id="y", url="https://x", title="Kit colmeia", price=Decimal("14.9"), rating=4.9, sales=100000)
    assert template_content(big)["message"]["hook"] == "Nota 4,9 e mais de 100.000 vendidos."
    from app.llm.validate import check

    assert [e for e in check(content) if "hashtags" not in e] == []


# --- composition (disclosure pattern from the CONAR 2026 guide, pp. 8, 22, 24-25) ----

def test_telegram_message_layout_publi_last_and_no_price_date(db, draft):
    product = catalog.get_product(db, draft.product_id)
    draft.headline, draft.text = "Kit <3 & cia", 'Tudo "no lugar"'
    draft.price_override, draft.price_set_at = Decimal("19.9"), datetime(2026, 12, 2, 15, tzinfo=UTC)
    html = compose.telegram_html(draft, product, "https://x?a=1&b=2")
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


def test_price_line_carries_shopee_discount(db, draft):
    product = catalog.get_product(db, draft.product_id)
    product.price, product.discount_rate = Decimal("106"), 39
    assert "✅ R$ 106,00 (39% OFF)" in compose.telegram_html(draft, product, "https://x")
    assert "✅ R$ 106,00 (39% OFF)" in compose.platform_texts(draft, product)["whatsapp"]


def test_price_line_drops_discount_for_typed_price_or_none(db, draft):
    product = catalog.get_product(db, draft.product_id)
    product.price, product.discount_rate = Decimal("106"), 0
    assert "✅ R$ 106,00\n" in compose.telegram_html(draft, product, "https://x")
    product.discount_rate = 39  # Shopee's rate is about Shopee's price, not one typed by hand
    draft.price_override, draft.price_set_at = Decimal("99"), datetime(2026, 12, 2, tzinfo=UTC)
    assert "✅ R$ 99,00\n" in compose.telegram_html(draft, product, "https://x")


def test_captions_put_publi_at_the_end_of_the_first_sentence(db, draft):
    draft.content = {**VALID, "meta": {}}
    product = catalog.get_product(db, draft.product_id)
    texts = compose.platform_texts(draft, product)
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


def test_whatsapp_and_video_texts(db, draft):
    draft.content = {**VALID, "meta": {}}
    draft.headline, draft.text = "Organizador *top*", "Fica _tudo_ no lugar"
    product = catalog.get_product(db, draft.product_id)
    texts = compose.platform_texts(draft, product)
    lines = texts["whatsapp"].splitlines()
    assert lines[:2] == ["ACHADO PRA COZINHA!", "*Organizador top*"] and "_tudo_" not in texts["whatsapp"]
    assert lines[-3:] == ["🛒 [cole o link]", "", "#publi"]
    assert texts["video_hook"] == VALID["video"]["on_screen_hook"]  # no #publi on screen; the caption covers it
    assert texts["pinterest_title"] == VALID["pinterest"]["title"]
    assert "🛍️ Link no perfil" in texts["video_caption"] and "🛍️ Link na bio" in texts["instagram"]
    assert "🛒 [cole o link]" in texts["facebook"]


def test_copy_without_a_kicker_still_composes(db, draft):
    old = json.loads(json.dumps(VALID))
    del old["message"]["kicker"]  # written by the v2 brief
    draft.content = {**old, "meta": {}}
    product = catalog.get_product(db, draft.product_id)
    html = compose.telegram_html(draft, product, "https://x")
    assert html.startswith("➡️ <b>")


def test_compose_falls_back_to_template_when_content_missing(db, draft):
    draft.content, draft.headline = None, None
    product = catalog.get_product(db, draft.product_id)
    texts = compose.platform_texts(draft, product)
    assert texts["pinterest_title"] and "#publi" in texts["instagram"]


def test_legacy_draft_without_copy_does_not_repeat_the_title(db, draft):
    product = catalog.get_product(db, draft.product_id)
    draft.content, draft.headline, draft.text = None, None, product.title  # a draft made before AI copy
    html = compose.telegram_html(draft, product, "https://x")
    assert html.count(product.title[:20]) <= 1


def test_copy_written_late_keeps_what_changed_meanwhile(person, draft):
    """The AI can take minutes; a rejection, a photo or the AI cost added meanwhile must survive its save."""
    from app.store import docs

    stale = drafts.get(person, draft.id)
    person.col("drafts").document(draft.id).update({
        "status": "rejected", "ai_cost": 0.5,
        "media": docs.ArrayUnion([{"file": "a.jpg", "kind": "image", "position": 0}])})
    assert write_copy(person, stale, FakeClient({}), now=NOW) == "template"
    after = drafts.get(person, draft.id)
    assert (after.status, after.ai_cost, len(after.media)) == ("rejected", 0.5, 1)
    assert after.content["meta"]["pool"] == "template"


def test_facebook_posts_carry_the_tracked_link(db, draft):
    draft.content = {**VALID, "meta": {}}
    product = catalog.get_product(db, draft.product_id)
    text, extra = compose.for_channel("facebook", draft, product, "https://l.example/fb1")
    assert "🛒 https://l.example/fb1" in text and extra == {"link": "https://l.example/fb1"}
    assert text.count("#publi") == 1 and "#publi" in text[:160]


def test_threads_text_keeps_publi_and_the_link_within_500_bytes(db, draft):
    caption = "Achei essa panela incrível. " + "Muito boa mesmo 😍 " * 60
    draft.content = {**VALID, "social": {**VALID["social"], "caption": caption}, "meta": {}}
    product = catalog.get_product(db, draft.product_id)
    text, extra = compose.for_channel("threads", draft, product, "https://l.example/th1")
    assert len(text.encode()) <= 500 and text.endswith("…\n\n🛒 https://l.example/th1")
    assert text.startswith("Achei essa panela incrível. #publi") and text.count("#") == 1
    assert extra == {"link": "https://l.example/th1"}


def _sample(**kw):
    return Product(id="fixture_t", program="fixture", external_id="t", title="Kit Organizador", url="https://x",
                   price=Decimal("39.90"), rating=4.8, sales=1200, **kw)


def test_template_hook_uses_the_discount():
    assert "40% OFF" in template_content(_sample(discount_rate=40))["message"]["hook"]
    assert template_content(_sample())["message"]["hook"] == "Nota 4,8 e mais de 1.200 vendidos."


@pytest.mark.parametrize(("shop_type", "said"), [([1], "Loja Oficial"), ([4], "Indicado"), ([], None)])
def test_template_hook_says_the_shops_seal(shop_type, said):
    hook = template_content(_sample(shop_type=shop_type))["message"]["hook"]
    assert (said in hook) if said else hook == "Nota 4,8 e mais de 1.200 vendidos."


@pytest.mark.parametrize(("shop_type", "trust"), [([1], "Loja Oficial"), ([2], "Indicado"), ([4], "Indicado"), ([], "")])
def test_facts_carry_the_shops_trust_line_and_discount(person, shop_type, trust):
    from app.services.copywriter import facts_for

    f = facts_for(person, _sample(shop_type=shop_type, discount_rate=25))
    assert (f.trust, f.discount_rate) == (trust, 25)
