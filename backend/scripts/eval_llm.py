"""Compare models x prompt variants on real Shopee products.

Run where the key lives (the VPS), e.g.:
    OPENROUTER_API_KEY=... python -m scripts.eval_llm --models a,b --variants v1,v2 --out report.json
"""

import argparse
import json
import os
import statistics
import sys
import time
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from app.llm.brief import Facts, build_messages
from app.llm.openrouter import LLMError, OpenRouterClient
from app.llm.validate import check

PRODUCTS = Path(__file__).with_name("eval_products.json")


def load_products(path: Path = PRODUCTS) -> list[Facts]:
    return [
        Facts(
            title=p["title"], price=Decimal(p["price"]), rating=p["rating"], sales=p["sales"],
            shop=p["shop"], niche=p["niche"], keywords=p["keywords"],
        )
        for p in json.loads(path.read_text(encoding="utf-8"))
    ]


def score(data: dict | None, error: str | None) -> dict:
    if error is not None:
        return {"valid": False, "violations": [error], "chars": 0}
    violations = check(data)
    chars = len(json.dumps(data, ensure_ascii=False))
    return {"valid": not violations, "violations": violations, "chars": chars}


def summarize(rows: list[dict]) -> list[dict]:
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for r in rows:
        groups[(r["model"], r["variant"])].append(r)
    out = []
    for (model, variant), rs in groups.items():
        latencies = [r["latency_ms"] for r in rs if r.get("latency_ms")]
        out.append({
            "model": model,
            "variant": variant,
            "runs": len(rs),
            "valid_rate": sum(r["valid"] for r in rs) / len(rs),
            "violations": sum(len(r["violations"]) for r in rs),
            "median_latency_ms": int(statistics.median(latencies)) if latencies else None,
            "cost": round(sum(r.get("cost") or 0 for r in rs), 6),
        })
    return sorted(out, key=lambda s: (-s["valid_rate"], s["violations"], s["median_latency_ms"] or 10**9))


def run(models: list[str], variants: list[str], products: list[Facts], client: OpenRouterClient,
        out: Path | None = None) -> list[dict]:
    rows = []
    for model in models:
        for variant in variants:
            for i, facts in enumerate(products):
                data, error, latency, cost = None, None, None, None
                try:
                    try:
                        res = client.complete(model, build_messages(facts, variant))
                    except LLMError as exc:
                        if exc.kind != "rate_limit" or (exc.retry_after or 60) > 90:
                            raise
                        time.sleep(exc.retry_after or 60)  # honour the hint once, then give up
                        res = client.complete(model, build_messages(facts, variant))
                    data, latency, cost = res.data, res.latency_ms, res.cost
                except LLMError as exc:
                    error = str(exc)
                except Exception as exc:  # a scoring/parsing bug must not lose the whole run
                    error = f"crash: {type(exc).__name__}: {exc}"
                rows.append({"model": model, "variant": variant, "product": i, "latency_ms": latency,
                             "cost": cost, "output": data, **score(data, error)})
                print(f"{model} {variant} #{i}: {'ok' if rows[-1]['valid'] else rows[-1]['violations'][:2]}",
                      file=sys.stderr, flush=True)
                if out:
                    out.write_text(json.dumps({"summary": summarize(rows), "rows": rows}, ensure_ascii=False, indent=1),
                                   encoding="utf-8")
                time.sleep(1)  # the client already paces free models to 20/min
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True)
    ap.add_argument("--variants", default="v1,v2")
    ap.add_argument("--products", type=int, default=8)
    ap.add_argument("--out", default="report.json")
    args = ap.parse_args()
    client = OpenRouterClient(os.environ["OPENROUTER_API_KEY"])
    rows = run(args.models.split(","), args.variants.split(","), load_products()[: args.products], client,
               out=Path(args.out))
    for s in summarize(rows):
        print(s)


if __name__ == "__main__":
    main()
