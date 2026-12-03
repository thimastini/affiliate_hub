"""Compare models x modes on real Shopee products.

Modes: "one" asks for every platform in one call; "split" makes one call per platform with its own brief.
Run where the key lives (the VPS), e.g.:
    OPENROUTER_API_KEY=... python -m scripts.eval_llm --models a,b --modes one,split --out report.json
"""

import argparse
import re
import json
import os
import statistics
import sys
import time
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from app.llm.brief import SECTIONS, Facts, build_messages, schema_for
from app.llm.openrouter import LLMError, OpenRouterClient
from app.llm.validate import check, normalize_hashtags

CURATOR = re.compile(r"\b(achei|separei|encontrei|selecionei|garimpei)\b", re.I)

PRODUCTS = Path(__file__).with_name("eval_products.json")


def load_products(path: Path = PRODUCTS) -> list[Facts]:
    return [
        Facts(
            title=p["title"], price=Decimal(p["price"]), rating=p["rating"], sales=p["sales"],
            shop=p["shop"], category=p["category"], keywords=p["keywords"],
        )
        for p in json.loads(path.read_text(encoding="utf-8"))
    ]


def score(data: dict | None, error: str | None) -> dict:
    if error is not None:
        return {"valid": False, "violations": [error], "chars": 0, "curator": False}
    for block in data.values():
        if isinstance(block, dict) and isinstance(block.get("hashtags"), list):
            block["hashtags"] = normalize_hashtags([t for t in block["hashtags"] if isinstance(t, str)])
    violations = check(data)
    chars = len(json.dumps(data, ensure_ascii=False))
    caption = (data.get("social") or {}).get("caption", "") if isinstance(data.get("social"), dict) else ""
    return {"valid": not violations, "violations": violations, "chars": chars,
            "curator": bool(CURATOR.search(caption or ""))}


def summarize(rows: list[dict]) -> list[dict]:
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for r in rows:
        groups[(r["model"], r["mode"])].append(r)
    out = []
    for (model, mode), rs in groups.items():
        latencies = [r["latency_ms"] for r in rs if r.get("latency_ms")]
        out.append({
            "model": model,
            "mode": mode,
            "runs": len(rs),
            "curator_rate": sum(r.get("curator", False) for r in rs) / len(rs),
            "valid_rate": sum(r["valid"] for r in rs) / len(rs),
            "violations": sum(len(r["violations"]) for r in rs),
            "median_latency_ms": int(statistics.median(latencies)) if latencies else None,
            "cost": round(sum(r.get("cost") or 0 for r in rs), 6),
        })
    return sorted(out, key=lambda s: (-s["valid_rate"], s["violations"], s["median_latency_ms"] or 10**9))


def _call(client: OpenRouterClient, model: str, messages: list[dict], schema: dict):
    try:
        return client.complete(model, messages, schema=schema)
    except LLMError as exc:
        if exc.kind != "rate_limit" or (exc.retry_after or 60) > 90:
            raise
        time.sleep(exc.retry_after or 60)  # honour the hint once, then give up
        return client.complete(model, messages, schema=schema)


def generate(client: OpenRouterClient, model: str, mode: str, facts: Facts) -> tuple[dict, int, float]:
    """The full answer plus total latency (ms) and cost, made in one call or one call per platform."""
    if mode == "one":
        res = _call(client, model, build_messages(facts), schema_for(None))
        return res.data, res.latency_ms, res.cost or 0
    data, latency, cost = {}, 0, 0.0
    for section in SECTIONS:
        res = _call(client, model, build_messages(facts, section=section), schema_for(section))
        data[section] = res.data.get(section) if isinstance(res.data, dict) else None
        latency, cost = latency + res.latency_ms, cost + (res.cost or 0)
    return data, latency, cost


def run(models: list[str], modes: list[str], products: list[Facts], client: OpenRouterClient,
        out: Path | None = None) -> list[dict]:
    rows = []
    for model in models:
        for mode in modes:
            for i, facts in enumerate(products):
                data, error, latency, cost = None, None, None, None
                try:
                    data, latency, cost = generate(client, model, mode, facts)
                except LLMError as exc:
                    error = str(exc)
                except Exception as exc:  # a scoring/parsing bug must not lose the whole run
                    error = f"crash: {type(exc).__name__}: {exc}"
                rows.append({"model": model, "mode": mode, "product": i, "latency_ms": latency,
                             "cost": cost, "output": data, **score(data, error)})
                print(f"{model} {mode} #{i}: {'ok' if rows[-1]['valid'] else rows[-1]['violations'][:2]}",
                      file=sys.stderr, flush=True)
                if out:
                    out.write_text(json.dumps({"summary": summarize(rows), "rows": rows}, ensure_ascii=False, indent=1),
                                   encoding="utf-8")
                time.sleep(1)  # the client already paces free models to 20/min
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True)
    ap.add_argument("--modes", default="one,split")
    ap.add_argument("--products", type=int, default=8)
    ap.add_argument("--out", default="report.json")
    args = ap.parse_args()
    client = OpenRouterClient(os.environ["OPENROUTER_API_KEY"])
    rows = run(args.models.split(","), args.modes.split(","), load_products()[: args.products], client,
               out=Path(args.out))
    for s in summarize(rows):
        print(s)


if __name__ == "__main__":
    main()
