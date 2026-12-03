"""Writes a draft's copy with the model pools: free (in order) -> paid (only if every free one failed) -> template."""

import logging
import re
import threading
import time as _time
from contextlib import nullcontext
from datetime import datetime, time, timedelta
from typing import Literal, Protocol

from app.llm.brief import DEFAULT_POOLS, PROMPT_VERSION, Facts, build_messages
from app.llm.openrouter import LLMError, LLMResult
from app.llm.validate import check, normalize_hashtags
from app.store import Db, catalog, categories, drafts
from app.store.records import Draft, LlmCall, Product
from app.store.users import get_setting
from app.timeutil import SP, now_utc, to_sp

log = logging.getLogger(__name__)

Mode = Literal["auto", "free", "paid"]
# Free models are off by default: paid copy is cheap enough to cover the month (Dec 2026).
DEFAULTS = {"free_enabled": False, "paid_enabled": True, "paid_daily_cap": 100}
# Rate-limited models rest until the time the response asked for (Retry-After / X-RateLimit-Reset).
COOLDOWNS: dict[str, datetime] = {}
DEFAULT_COOLDOWN = 60  # seconds, when a 429 gives no hint
MAX_COOLDOWN = 24 * 3600
# How long a model rests after each kind of failure (seconds); rate limits use the response's hint.
FAILURE_COOLDOWN = {"timeout": 60, "http": 60, "not_found": 3600}
_clock = _time.monotonic  # patched in tests
# Paid check-call-log runs under one lock so parallel runs (scheduler + "Gerar de novo") can't overshoot
# the daily cap. Paid calls are rare, so serialising them costs nothing noticeable.
_paid_lock = threading.Lock()
REGENERATE_DEADLINE = 90  # seconds a "Gerar de novo" click may spend trying models


class CopyUnavailable(Exception):
    """An explicit regenerate found no working model; the draft's existing copy was left untouched."""


class Client(Protocol):
    def complete(self, model: str, messages: list[dict], strict_schema: bool = True) -> LLMResult: ...


def llm_config(db: Db) -> dict:
    return {**DEFAULT_POOLS, **DEFAULTS, **get_setting(db, "llm")}


def _short_name(title: str) -> str:
    name = re.split(r"\s[|–-]\s", title)[0].strip()
    if name.isupper():
        name = name.capitalize()
    return name[:80].rstrip()


def template_content(product: Product) -> dict:
    """Plain copy that never needs a model; same shape as the model's answer."""
    name = _short_name(product.title)
    hook = "Achadinho com ótima avaliação na Shopee."
    if product.rating and product.sales:
        sales = f"{product.sales:,}".replace(",", ".")
        hook = f"Nota {str(product.rating).replace('.', ',')} e mais de {sales} vendidos."
    if product.discount_rate:
        hook = f"{product.discount_rate}% OFF. {hook}"
    seal = {"Loja Oficial": "Loja Oficial da Shopee.", "Indicado": "Loja com selo Indicado da Shopee."}.get(
        trust_line(product.shop_type))
    if seal:
        hook = f"{hook} {seal}"
    tags = ["#achadinhos", "#achadinhosdashopee", "#shopee"]
    return {
        "message": {"kicker": "Achadinho do dia", "headline": name, "hook": hook},
        "pinterest": {"title": name[:100], "description": f"{name}. {hook}", "hashtags": tags},
        "social": {"caption": f"{name} 🛍️ {hook}", "hashtags": tags},
        "video": {"on_screen_hook": name[:60], "caption": f"{name}. {hook}"[:300], "shorts_title": name[:90], "hashtags": tags},
    }


def free_availability(db: Db, now: datetime | None = None) -> dict:
    """Is any free model usable right now? If not, when does the first one come back?"""
    now = now or now_utc()
    cfg = llm_config(db)
    models = cfg["free"]
    ends = [COOLDOWNS[m] for m in models if m in COOLDOWNS and COOLDOWNS[m] > now]
    if not cfg["free_enabled"] or not models:
        return {"enabled": cfg["free_enabled"], "available": False, "available_at": None}
    if len(ends) < len(models):
        return {"enabled": True, "available": True, "available_at": None}
    return {"enabled": True, "available": False, "available_at": min(ends)}


def trust_line(shop_type: list[int]) -> str:
    """Shopee's seal for the shop: 1 = Loja Oficial (Mall), 2 / 4 = Indicado (Preferred, Preferred Plus)."""
    return "Loja Oficial" if 1 in shop_type else "Indicado" if {2, 4} & set(shop_type) else ""


def facts_for(db: Db, product: Product) -> Facts:
    category = categories.get(db, product.category_id)
    return Facts(
        title=product.title,
        price=product.price or 0,
        rating=product.rating,
        sales=product.sales,
        shop=product.shop_name or "",
        category=categories.name(db.client, product.category_id) or "Casa",
        keywords=category.keywords if category else [],
        discount_rate=product.discount_rate,
        trust=trust_line(product.shop_type),
    )


def _log(db: Db, draft: Draft, pool: str, model: str | None, ok: bool, error: str | None = None,
         result: LLMResult | None = None) -> None:
    cost = result.cost if result else None
    drafts.log_llm_call(db, LlmCall(
        id="", draft_id=draft.id, model=model, pool=pool, ok=ok, error=error,
        latency_ms=result.latency_ms if result else None,
        prompt_tokens=result.prompt_tokens if result else None,
        completion_tokens=result.completion_tokens if result else None,
        cost=cost, billed=ok or (error or "").startswith("invalid:"),
    ))
    if cost and cost > 0:
        draft.ai_cost = (draft.ai_cost or 0) + cost  # the store added it too; keep the copy we'll save in step


def _normalize(data: dict) -> None:
    """Hashtags get their '#' before validation, so a model's "publi" is caught as '#publi'."""
    for section in ("pinterest", "social", "video"):
        block = data.get(section) if isinstance(data, dict) else None
        if isinstance(block, dict) and isinstance(block.get("hashtags"), list):
            block["hashtags"] = normalize_hashtags([t for t in block["hashtags"] if isinstance(t, str)])


def _apply(draft: Draft, data: dict, model: str | None, pool: str, now: datetime) -> None:
    _normalize(data)
    draft.content = {**data, "meta": {"model": model, "pool": pool, "prompt_version": PROMPT_VERSION,
                                      "generated_at": now.isoformat()}}
    draft.headline = data["message"]["headline"]
    draft.text = data["message"]["hook"]


def _paid_today(db: Db, now: datetime) -> int:
    start = datetime.combine(to_sp(now).date(), time(0), tzinfo=SP)
    return drafts.paid_calls_since(db, start)  # billed attempts: successes and answers that failed validation


def write_copy(db: Db, draft: Draft, client: Client | None, mode: Mode = "auto",
               now: datetime | None = None, deadline_s: float | None = None) -> str:
    """Fill draft.content/headline/text. Returns the pool that wrote it: free | paid | template.

    mode "free"/"paid" (the regenerate button) never falls back to the template over existing copy:
    it raises CopyUnavailable instead. deadline_s bounds how long it keeps trying models.
    """
    now = now or now_utc()
    started = _clock()
    product = catalog.get_product(db, draft.product_id)
    cfg = llm_config(db)
    reason = "no api key"

    def at() -> datetime:  # "now" moved forward by the time already spent on slow models
        return now + timedelta(seconds=_clock() - started)

    if client is not None:
        pools: list[tuple[str, list[str]]] = []
        if mode in ("auto", "free") and cfg["free_enabled"]:
            pools.append(("free", cfg["free"]))
        if mode == "paid" or (mode == "auto" and cfg["paid_enabled"]):
            pools.append(("paid", cfg["paid"]))
        reason = "free models are turned off" if mode == "free" else "no models configured"
        messages = build_messages(facts_for(db, product))
        out_of_time = False
        for pool, models in pools:
            capped = False
            for model in models:
                if deadline_s is not None and _clock() - started > deadline_s:
                    reason, out_of_time = f"time limit reached ({deadline_s:.0f} s)", True
                    break
                resting = COOLDOWNS.get(model)
                if resting and resting > at():
                    reason = f"{model} cooling down until {to_sp(resting):%H:%M}"
                    continue
                with _paid_lock if pool == "paid" else nullcontext():
                    if pool == "paid" and _paid_today(db, now) >= cfg["paid_daily_cap"]:
                        reason, capped = "paid daily cap reached", True
                        break
                    outcome = _attempt(db, draft, client, pool, model, messages, at)
                if isinstance(outcome, str):
                    log.info("%s: %s", model, outcome)
                    reason = outcome
                    continue
                log.info("%s wrote it", model)
                _apply(draft, outcome.data, outcome.model, pool, now)
                drafts.update(db, draft, "content", "headline", "text")
                return pool
            if out_of_time or capped:
                break
        if mode == "auto" and not cfg["paid_enabled"] and reason != "paid daily cap reached":
            reason = f"{reason} (paid fallback disabled)"
    if mode != "auto" and draft.content is not None:
        # An explicit regenerate that found no model keeps the copy (and hand edits) it already had.
        raise CopyUnavailable(reason)
    log.info("Default text: %s", reason)
    _apply(draft, template_content(product), None, "template", now)
    _log(db, draft, "template", None, False, reason)
    drafts.update(db, draft, "content", "headline", "text")
    return "template"


def _attempt(db: Db, draft: Draft, client: Client, pool: str, model: str, messages: list[dict],
             at) -> LLMResult | str:
    """One model call, logged. Returns the result, or the failure reason."""
    try:
        result = client.complete(model, messages)
    except LLMError as exc:
        if exc.kind == "rate_limit":
            wait = min(exc.retry_after or DEFAULT_COOLDOWN, MAX_COOLDOWN)
        else:
            wait = FAILURE_COOLDOWN.get(exc.kind, 0)
        if wait:
            COOLDOWNS[model] = at() + timedelta(seconds=wait)
        _log(db, draft, pool, model, False, str(exc))
        return str(exc)
    except Exception as exc:  # an unexpected client bug must never stop the draft job
        reason = f"unexpected: {type(exc).__name__}: {exc}"
        _log(db, draft, pool, model, False, reason)
        return reason
    _normalize(result.data)
    problems = check(result.data)
    if problems:
        reason = "invalid: " + "; ".join(problems[:3])
        _log(db, draft, pool, model, False, reason, result)
        return reason
    _log(db, draft, pool, result.model, True, None, result)
    return result
