import json

from scripts.eval_llm import load_products, score, summarize
from tests.test_llm_core import VALID


def test_score_counts_violations():
    good = score(VALID, None)
    assert good == {"valid": True, "violations": [], "chars": good["chars"]}
    assert good["chars"] > 0
    bad = json.loads(json.dumps(VALID))
    bad["message"]["hook"] = "Por R$ 10"
    result = score(bad, None)
    assert result["valid"] is False and len(result["violations"]) == 1


def test_score_records_call_error():
    assert score(None, "rate_limit: slow down") == {"valid": False, "violations": ["rate_limit: slow down"], "chars": 0}


def test_load_products_builds_facts():
    products = load_products()
    assert len(products) == 8
    assert products[0].title.startswith("Organizador de Cozinha")


def test_summarize_ranks_by_valid_rate_then_violations():
    rows = [
        {"model": "a", "variant": "v1", "valid": True, "violations": [], "latency_ms": 900, "cost": 0},
        {"model": "a", "variant": "v1", "valid": False, "violations": ["x"], "latency_ms": 900, "cost": 0},
        {"model": "b", "variant": "v1", "valid": True, "violations": [], "latency_ms": 2000, "cost": 0},
    ]
    summary = summarize(rows)
    assert [s["model"] for s in summary] == ["b", "a"]
    assert summary[1]["valid_rate"] == 0.5
