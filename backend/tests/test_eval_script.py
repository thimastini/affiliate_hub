import json

from app.llm.openrouter import LLMResult
from scripts.eval_llm import generate, load_products, score, summarize
from tests.test_llm_core import FACTS, VALID


def test_score_counts_violations():
    good = score(VALID, None)
    assert good == {"valid": True, "violations": [], "chars": good["chars"], "curator": False}
    assert good["chars"] > 0
    bad = json.loads(json.dumps(VALID))
    bad["message"]["hook"] = "Por R$ 10"
    result = score(bad, None)
    assert result["valid"] is False and len(result["violations"]) == 1


def test_score_records_call_error():
    assert score(None, "rate_limit: slow down") == {"valid": False, "violations": ["rate_limit: slow down"], "chars": 0,
                                                     "curator": False}


def test_load_products_builds_facts():
    products = load_products()
    assert len(products) == 8
    assert products[0].title.startswith("Organizador de Cozinha")


def test_summarize_ranks_by_valid_rate_then_violations():
    rows = [
        {"model": "a", "mode": "one", "valid": True, "violations": [], "latency_ms": 900, "cost": 0},
        {"model": "a", "mode": "one", "valid": False, "violations": ["x"], "latency_ms": 900, "cost": 0},
        {"model": "b", "mode": "one", "valid": True, "violations": [], "latency_ms": 2000, "cost": 0},
    ]
    summary = summarize(rows)
    assert [s["model"] for s in summary] == ["b", "a"]
    assert summary[1]["valid_rate"] == 0.5


def test_score_spots_the_curator_voice():
    data = json.loads(json.dumps(VALID))
    data["social"]["caption"] = "Achei um organizador que resolve o armário. Qual cantinho precisa de ajuda?"
    assert score(data, None)["curator"] is True


def test_split_mode_makes_one_call_per_platform_and_merges():
    calls = []

    class Client:
        def complete(self, model, messages, schema=None):
            section = next(iter(schema["properties"]))
            calls.append(section)
            return LLMResult({section: VALID[section]}, model, 1, 1, 0.001, 100)

    data, latency, cost = generate(Client(), "m", "split", FACTS)
    assert calls == ["message", "pinterest", "social", "video"]
    assert data == VALID and latency == 400 and round(cost, 3) == 0.004
