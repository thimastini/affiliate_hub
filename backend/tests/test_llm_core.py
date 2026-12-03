import json
from decimal import Decimal

import httpx
import pytest

from app.llm.brief import PROMPT_VERSION, SCHEMA, Facts, build_messages
from app.llm.openrouter import LLMError, OpenRouterClient
from app.llm.validate import check, extract_json

VALID = {
    "message": {"kicker": "Achado pra cozinha!", "headline": "Organizador 5 em 1 pra cozinha", "hook": "Tampa, panela e talher no lugar certo. Acabou a avalanche no armário."},
    "pinterest": {
        "title": "Cozinha organizada com um suporte só",
        "description": "Panela, tampa e talher cada um no seu canto. Quem tem armário pequeno vai entender.",
        "hashtags": ["#cozinhaorganizada", "#achadinhos", "#organizacao"],
    },
    "social": {
        "caption": "Esse suporte resolveu meu armário 😮‍💨 Qual cantinho da sua cozinha mais precisa de ajuda?",
        "hashtags": ["#achadinhosdashopee", "#cozinha", "#organizacao"],
    },
    "video": {
        "on_screen_hook": "Seu armário de panelas também é assim?",
        "caption": "Organizador 5 em 1: tampa, panela e talher no lugar.",
        "shorts_title": "Organizador de panelas que cabe em qualquer armário",
        "hashtags": ["#achadinhos", "#cozinha", "#organizacao"],
    },
}

FACTS = Facts(
    title="Organizador de Cozinha 5 em 1 Suporte para Tampas, Panelas, Talheres e Porta-Tempero",
    price=Decimal("20.95"), rating=4.9, sales=30000, shop="", category="Casa e cozinha",
    keywords=["organizador cozinha"],
)


def test_extract_json_handles_fences_and_prose():
    text = 'Claro! Aqui está:\n```json\n' + json.dumps(VALID) + '\n```\nEspero que ajude.'
    assert extract_json(text) == VALID
    assert extract_json(json.dumps(VALID)) == VALID
    with pytest.raises(ValueError):
        extract_json("sem json aqui")


def test_check_accepts_valid_sample():
    assert check(VALID) == []


@pytest.mark.parametrize(
    ("path", "text"),
    [
        (("message", "hook"), "Por apenas R$ 20,95!"),
        (("social", "caption"), "Com 16% de desconto"),
        (("pinterest", "description"), "Compre em https://shopee.com.br/x"),
        (("video", "caption"), "Descubra o organizador que vai transformar sua rotina"),
        (("message", "hook"), "Frete grátis hoje"),
        (("social", "caption"), "#publi organizador"),
        (("social", "caption"), "Comprei e virou meu xodó."),
        (("message", "hook"), "Tenho aqui em casa e recomendo."),
        (("video", "caption"), "Testei e aprovei esse organizador."),
    ],
)
def test_check_rejects_price_percent_link_and_banned_phrase(path, text):
    data = json.loads(json.dumps(VALID))
    data[path[0]][path[1]] = text
    assert check(data), f"expected a violation for {text!r}"


def test_check_enforces_lengths_and_hashtag_counts():
    data = json.loads(json.dumps(VALID))
    data["message"]["headline"] = "x" * 81
    data["pinterest"]["hashtags"] = ["#a"]
    errors = check(data)
    assert any("headline" in e for e in errors)
    assert any("hashtags" in e for e in errors)
    assert check({"message": {}}) != []


@pytest.mark.parametrize(
    "data",
    [
        {**VALID, "message": "Organizador top"},  # section as plain text
        {**VALID, "social": ["a", "b"]},  # section as a list
        {**VALID, "pinterest": {**VALID["pinterest"], "hashtags": "#a #b #c"}},  # hashtags as one string
        "not an object",
    ],
)
def test_check_rejects_wrong_shapes_without_crashing(data):
    assert check(data) != []


def test_invalid_json_error_includes_a_snippet_of_the_answer():
    def handler(req):
        return ok_response("Claro! Segue o texto para o produto sem JSON nenhum")

    with pytest.raises(LLMError) as e:
        make_client(handler).complete("m", build_messages(FACTS))
    assert "Claro! Segue" in str(e.value)


def test_client_disables_reasoning_and_leaves_room_for_the_answer():
    seen = {}

    def handler(req):
        seen.update(json.loads(req.content))
        return ok_response(json.dumps(VALID))

    make_client(handler).complete("m", build_messages(FACTS))
    assert seen["reasoning"] == {"enabled": False}
    assert seen["max_tokens"] >= 4000


def test_client_retries_with_low_reasoning_when_model_requires_it():
    bodies = []

    def handler(req):
        bodies.append(json.loads(req.content))
        if len(bodies) == 1:
            return httpx.Response(400, json={"error": {"message": "Reasoning is mandatory for this endpoint and cannot be disabled."}})
        return ok_response(json.dumps(VALID))

    assert make_client(handler).complete("m", build_messages(FACTS)).data == VALID
    assert bodies[1]["reasoning"] == {"effort": "low", "exclude": True}


def test_banned_phrases_match_whole_words_only():
    data = json.loads(json.dumps(VALID))
    data["social"]["caption"] = "Sua pia vive molhada? Onde você ia guardar isso hoje?"
    assert check(data) == []
    data["social"]["caption"] = "Sua pia vive molhada? Só hoje esse achado."
    assert any("so hoje" in e for e in check(data))


def test_first_sentence_must_fit_the_feed_preview():
    data = json.loads(json.dumps(VALID))
    data["social"]["caption"] = "Esse organizador " + "muito " * 20 + "bom resolve o armário. Qual o seu?"
    assert any("first sentence" in e for e in check(data))
    data["social"]["caption"] = "Seu armário também é assim? " + "Tudo no lugar. " * 10
    assert check(data) == []


def test_check_can_validate_one_platform_only():
    assert check({"social": VALID["social"]}, sections=("social",)) == []
    assert check({"social": VALID["social"]}) != []  # the full check wants all four


def test_build_messages_for_one_platform_only_carries_its_guide():
    msgs = build_messages(FACTS, section="pinterest")
    system, example = msgs[0]["content"], json.loads(msgs[2]["content"])
    assert "PINTEREST" in system and "INSTAGRAM" not in system and "TELEGRAM" not in system
    assert list(example) == ["pinterest"]
    assert '{"pinterest": {...}}' in system


def test_schema_lists_all_four_styles():
    assert set(SCHEMA["properties"]) == {"message", "pinterest", "social", "video"}
    assert SCHEMA["additionalProperties"] is False


def test_build_messages_includes_facts_and_never_asks_for_price():
    msgs = build_messages(FACTS, PROMPT_VERSION)
    system, user = msgs[0]["content"], msgs[-1]["content"]
    assert msgs[0]["role"] == "system"
    assert FACTS.title in user
    assert "nunca" in system.lower() and "preço" in system.lower()
    assert "json" in system.lower()


def make_client(handler):
    return OpenRouterClient("key", client=httpx.Client(transport=httpx.MockTransport(handler)))


def ok_response(content, model="google/gemma-4-31b-it:free"):
    return httpx.Response(200, json={
        "model": model,
        "choices": [{"message": {"content": content}}],
        "usage": {"prompt_tokens": 900, "completion_tokens": 400, "cost": 0.00042},
    })


def test_client_parses_success_with_usage_cost():
    seen = {}

    def handler(req):
        seen["auth"] = req.headers["Authorization"]
        seen["body"] = json.loads(req.content)
        return ok_response("```json\n" + json.dumps(VALID) + "\n```")

    result = make_client(handler).complete("google/gemma-4-31b-it:free", build_messages(FACTS))
    assert result.data == VALID
    assert (result.prompt_tokens, result.completion_tokens) == (900, 400)
    assert result.cost == pytest.approx(0.00042)
    assert seen["auth"] == "Bearer key"
    assert seen["body"]["response_format"]["type"] == "json_schema"
    assert seen["body"]["usage"] == {"include": True}


@pytest.mark.parametrize(
    ("response", "kind"),
    [
        (httpx.Response(429, json={"error": {"message": "rate limited"}}), "rate_limit"),
        (httpx.Response(404, json={"error": {"message": "No endpoints found"}}), "not_found"),
        (httpx.Response(502, json={"error": {"message": "bad gateway"}}), "http"),
        (None, "invalid_json"),
    ],
)
def test_client_maps_errors_to_llmerror_kinds(response, kind):
    def handler(req):
        return response if response is not None else ok_response("desculpe, não consigo")

    with pytest.raises(LLMError) as e:
        make_client(handler).complete("m", build_messages(FACTS))
    assert e.value.kind == kind


def test_client_timeout_kind():
    def handler(req):
        raise httpx.ReadTimeout("slow", request=req)

    with pytest.raises(LLMError) as e:
        make_client(handler).complete("m", build_messages(FACTS))
    assert e.value.kind == "timeout"


def test_client_error_in_200_body():
    def handler(req):
        return httpx.Response(200, json={"error": {"message": "Provider returned error", "code": 429}})

    with pytest.raises(LLMError) as e:
        make_client(handler).complete("m", build_messages(FACTS))
    assert e.value.kind == "rate_limit"


def test_facts_mention_the_discount_and_official_shop():
    from dataclasses import replace

    from app.llm.brief import facts_text

    text = facts_text(replace(FACTS, discount_rate=68, trust="Loja Oficial"))
    assert "Desconto: 68%" in text and "Selo da loja: Loja Oficial" in text
    plain = facts_text(FACTS)
    assert "Desconto" not in plain and "Selo da loja" not in plain
