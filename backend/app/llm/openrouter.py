"""Minimal OpenRouter Chat Completions client returning parsed JSON answers."""

import time
from dataclasses import dataclass

import httpx

from app.llm.brief import SCHEMA
from app.llm.validate import extract_json

URL = "https://openrouter.ai/api/v1/chat/completions"
TIMEOUT = 60.0
MAX_TOKENS = 4000
NO_REASONING = {"enabled": False}
LOW_REASONING = {"effort": "low", "exclude": True}


class LLMError(Exception):
    """kind: rate_limit | http | timeout | invalid_json | not_found"""

    def __init__(self, kind: str, message: str):
        super().__init__(f"{kind}: {message}")
        self.kind = kind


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
    def __init__(self, api_key: str, client: httpx.Client | None = None):
        self.api_key = api_key
        self.client = client or httpx.Client(timeout=TIMEOUT)

    def _post(self, body: dict) -> httpx.Response:
        try:
            return self.client.post(URL, json=body, headers={"Authorization": f"Bearer {self.api_key}"})
        except httpx.TimeoutException as exc:
            raise LLMError("timeout", str(exc)) from exc
        except httpx.HTTPError as exc:
            raise LLMError("http", str(exc)) from exc

    def complete(self, model: str, messages: list[dict], strict_schema: bool = True,
                 reasoning: dict = NO_REASONING) -> LLMResult:
        response_format = (
            {"type": "json_schema", "json_schema": {"name": "post_copy", "strict": True, "schema": SCHEMA}}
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
        started = time.monotonic()
        resp = self._post(body)
        try:
            payload = resp.json()
        except ValueError:
            payload = {}
        if resp.status_code == 400:
            message = str((payload.get("error") or {}).get("message", "")).lower()
            if "reasoning" in message and reasoning == NO_REASONING:
                # Some models can't turn reasoning off: keep it short and out of the answer.
                return self.complete(model, messages, strict_schema, reasoning=LOW_REASONING)
            if strict_schema:
                # Some providers reject json_schema; json_object plus our own validation still works.
                return self.complete(model, messages, strict_schema=False, reasoning=reasoning)
        if resp.status_code >= 400:
            message = (payload.get("error") or {}).get("message") or resp.text[:200]
            raise LLMError(_kind_for(resp.status_code), message)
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
