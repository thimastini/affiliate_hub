"""Writes a draft's copy with the model pools: free (in order) -> paid (only if every free one failed) -> template."""

import re
import threading
import time as _time
from contextlib import nullcontext
from datetime import datetime, time, timedelta
from typing import Literal, Protocol

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.llm.brief import DEFAULT_POOLS, PROMPT_VERSION, Facts, build_messages
from app.llm.openrouter import LLMError, LLMResult
from app.llm.validate import check, normalize_hashtags
from app.models import Draft, LlmCall, Niche, Product, Setting
from app.timeutil import SP, now_utc, to_sp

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


def llm_config(session: Session) -> dict:
    row = session.get(Setting, "llm")
    return {**DEFAULT_POOLS, **DEFAULTS, **(row.value if row else {})}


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
    tags = ["#achadinhos", "#achadinhosdashopee", "#shopee"]
    return {
        "message": {"kicker": "Achadinho do dia", "headline": name, "hook": hook},
        "pinterest": {"title": name[:100], "description": f"{name}. {hook}", "hashtags": tags},
        "social": {"caption": f"{name} 🛍️ {hook}", "hashtags": tags},
        "video": {"on_screen_hook": name[:60], "caption": f"{name}. {hook}"[:300], "shorts_title": name[:90], "hashtags": tags},
    }


def free_availability(session: Session, now: datetime | None = None) -> dict:
    """Is any free model usable right now? If not, when does the first one come back?"""
    now = now or now_utc()
    cfg = llm_config(session)
    models = cfg["free"]
    ends = [COOLDOWNS[m] for m in models if m in COOLDOWNS and COOLDOWNS[m] > now]
    if not cfg["free_enabled"] or not models:
        return {"enabled": cfg["free_enabled"], "available": False, "available_at": None}
    if len(ends) < len(models):
        return {"enabled": True, "available": True, "available_at": None}
    return {"enabled": True, "available": False, "available_at": min(ends)}


def facts_for(session: Session, product: Product) -> Facts:
    niche = session.get(Niche, product.niche_id) if product.niche_id else None
    return Facts(
        title=product.title,
        price=product.price or 0,
        rating=product.rating,
        sales=product.sales,
        shop=product.shop_name or "",
        niche=niche.name if niche else "Casa",
        keywords=niche.keywords if niche else [],
    )


def _log(session: Session, draft: Draft, pool: str, model: str | None, ok: bool, error: str | None = None,
         result: LLMResult | None = None) -> None:
    session.add(LlmCall(
        draft_id=draft.id, model=model, pool=pool, ok=ok, error=error,
        latency_ms=result.latency_ms if result else None,
        prompt_tokens=result.prompt_tokens if result else None,
        completion_tokens=result.completion_tokens if result else None,
        cost=result.cost if result else None,
    ))
    session.commit()  # commit each attempt: no write lock is held while the next model call runs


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


def _paid_today(session: Session, now: datetime) -> int:
    start = datetime.combine(to_sp(now).date(), time(0), tzinfo=SP)
    return session.scalar(
        select(func.count(LlmCall.id)).where(
            LlmCall.pool == "paid",
            LlmCall.created_at >= start,
            # Billed attempts only: successes, and answers that came back but failed validation.
            (LlmCall.ok.is_(True)) | (LlmCall.error.like("invalid:%")),
        )
    ) or 0


def write_copy(session: Session, draft: Draft, client: Client | None, mode: Mode = "auto",
               now: datetime | None = None, deadline_s: float | None = None) -> str:
    """Fill draft.content/headline/text. Returns the pool that wrote it: free | paid | template.

    mode "free"/"paid" (the regenerate button) never falls back to the template over existing copy:
    it raises CopyUnavailable instead. deadline_s bounds how long it keeps trying models.
    """
    now = now or now_utc()
    started = _clock()
    product = session.get(Product, draft.product_id)
    cfg = llm_config(session)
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
        messages = build_messages(facts_for(session, product))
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
                    if pool == "paid" and _paid_today(session, now) >= cfg["paid_daily_cap"]:
                        reason, capped = "paid daily cap reached", True
                        break
                    outcome = _attempt(session, draft, client, pool, model, messages, at)
                if isinstance(outcome, str):
                    reason = outcome
                    continue
                _apply(draft, outcome.data, outcome.model, pool, now)
                session.commit()
                return pool
            if out_of_time or capped:
                break
        if mode == "auto" and not cfg["paid_enabled"] and reason != "paid daily cap reached":
            reason = f"{reason} (paid fallback disabled)"
    if mode != "auto" and draft.content is not None:
        # An explicit regenerate that found no model keeps the copy (and hand edits) it already had.
        raise CopyUnavailable(reason)
    _apply(draft, template_content(product), None, "template", now)
    _log(session, draft, "template", None, False, reason)
    return "template"


def _attempt(session: Session, draft: Draft, client: Client, pool: str, model: str, messages: list[dict],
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
        _log(session, draft, pool, model, False, str(exc))
        return str(exc)
    except Exception as exc:  # an unexpected client bug must never stop the draft job
        reason = f"unexpected: {type(exc).__name__}: {exc}"
        _log(session, draft, pool, model, False, reason)
        return reason
    _normalize(result.data)
    problems = check(result.data)
    if problems:
        reason = "invalid: " + "; ".join(problems[:3])
        _log(session, draft, pool, model, False, reason, result)
        return reason
    _log(session, draft, pool, result.model, True, None, result)
    return result
