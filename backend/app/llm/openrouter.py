"""Minimal OpenRouter Chat Completions client returning parsed JSON answers."""

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

import httpx

from app.llm.brief import SCHEMA
from app.llm.validate import extract_json

URL = "https://openrouter.ai/api/v1/chat/completions"
TIMEOUT = 60.0
MAX_TOKENS = 4000
NO_REASONING = {"enabled": False}
LOW_REASONING = {"effort": "low", "exclude": True}
# OpenRouter: free models allow 20 requests/minute per account -> space calls just over 3 s apart.
FREE_MIN_INTERVAL = 3.1
_last_free_call = [0.0]  # shared by every client in the process
_free_lock = threading.Lock()


class LLMError(Exception):
    """kind: rate_limit | http | timeout | invalid_json | not_found.
    retry_after: seconds to wait, from Retry-After / X-RateLimit-Reset when the response gave one."""

    def __init__(self, kind: str, message: str, retry_after: float | None = None):
        super().__init__(f"{kind}: {message}")
        self.kind = kind
        self.retry_after = retry_after


@dataclass(frozen=True)
class LLMResult:
    data: dict
    model: str
    prompt_tokens: int
    completion_tokens: int
    cost: float | None
    latency_ms: int


def _kind_for(status: int | None) -> str:
    if status == 429:
        return "rate_limit"
    if status == 404:
        return "not_found"
    return "http"


class OpenRouterClient:
    def __init__(self, api_key: str, client: httpx.Client | None = None,
                 clock: Callable[[], float] = time.time, sleep: Callable[[float], None] = time.sleep):
        self.api_key = api_key
        self.client = client or httpx.Client(timeout=TIMEOUT)
        self.clock = clock
        self.sleep = sleep

    def _pace(self, model: str) -> None:
        if not model.endswith(":free"):
            return  # paid models have no platform request cap
        with _free_lock:
            wait = FREE_MIN_INTERVAL - (self.clock() - _last_free_call[0])
            if wait > 0:
                self.sleep(wait)
            _last_free_call[0] = self.clock()

    def _retry_after(self, resp: httpx.Response) -> float | None:
        """Seconds to wait from Retry-After (seconds) or X-RateLimit-Reset (epoch ms); None if absent or odd."""
        try:
            value = resp.headers.get("Retry-After")
            if value and value.strip().replace(".", "", 1).isdigit():
                return float(value)
            reset = resp.headers.get("X-RateLimit-Reset")
            if reset and reset.isdigit() and len(reset) <= 15:
                return max(0.0, int(reset) / 1000 - self.clock())
        except (ValueError, OverflowError):
            pass
        return None  # e.g. an HTTP-date Retry-After: the caller uses its default cooldown

    def _post(self, body: dict) -> httpx.Response:
        try:
            return self.client.post(URL, json=body, headers={"Authorization": f"Bearer {self.api_key}"})
        except httpx.TimeoutException as exc:
            raise LLMError("timeout", str(exc)) from exc
        except httpx.HTTPError as exc:
            raise LLMError("http", str(exc)) from exc

    def complete(self, model: str, messages: list[dict], strict_schema: bool = True,
                 reasoning: dict = NO_REASONING, schema: dict = SCHEMA) -> LLMResult:
        response_format = (
            {"type": "json_schema", "json_schema": {"name": "post_copy", "strict": True, "schema": schema}}
            if strict_schema
            else {"type": "json_object"}
        )
        body = {
            "model": model,
            "messages": messages,
            "temperature": 0.8,
            # "Thinking" models spend hundreds of tokens before answering; leave room for the answer.
            "max_tokens": MAX_TOKENS,
            "reasoning": reasoning,
            "response_format": response_format,
            "usage": {"include": True},
        }
        self._pace(model)
        started = time.monotonic()
        resp = self._post(body)
        try:
            payload = resp.json()
        except ValueError:
            payload = {}
        if not isinstance(payload, dict):
            payload = {}  # e.g. a body of `null` or a list: treated as an unparseable answer below
        if resp.status_code == 400:
            message = str((payload.get("error") or {}).get("message", "")).lower()
            if "not a valid model" in message or "model not found" in message or "no endpoints found" in message:
                raise LLMError("not_found", message)  # a retry with json_object would just fail again
            if "reasoning" in message and reasoning == NO_REASONING:
                # Some models can't turn reasoning off: keep it short and out of the answer.
                return self.complete(model, messages, strict_schema, reasoning=LOW_REASONING, schema=schema)
            if strict_schema:
                # Some providers reject json_schema; json_object plus our own validation still works.
                return self.complete(model, messages, strict_schema=False, reasoning=reasoning, schema=schema)
        if resp.status_code >= 400:
            message = (payload.get("error") or {}).get("message") or resp.text[:200]
            retry_after = self._retry_after(resp) if resp.status_code in (402, 429, 503) else None
            kind = "rate_limit" if resp.status_code == 503 and retry_after is not None else _kind_for(resp.status_code)
            raise LLMError(kind, message, retry_after)
        if "error" in payload:
            err = payload["error"] or {}
            raise LLMError(_kind_for(err.get("code")), str(err.get("message", "provider error")))
        content = None
        try:
            content = payload["choices"][0]["message"]["content"]
            data = extract_json(content)
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            snippet = repr((content or "")[:80])
            raise LLMError("invalid_json", f"unparseable answer ({exc}): {snippet}") from exc
        usage = payload.get("usage") or {}
        return LLMResult(
            data=data,
            model=payload.get("model", model),
            prompt_tokens=int(usage.get("prompt_tokens") or 0),
            completion_tokens=int(usage.get("completion_tokens") or 0),
            cost=usage.get("cost"),
            latency_ms=int((time.monotonic() - started) * 1000),
        )
