"""Calling outside APIs the way their docs ask: back off with jitter, honour Retry-After, read error pages.

What may be repeated is decided where each call is made: only a request that can't post twice is sent again
(a read, an upload chunk, or one the service turned away for rate and so never handled).
"""

import random
import time
from email.utils import parsedate_to_datetime

import httpx

TRANSIENT = frozenset({500, 502, 503, 504})  # the service's own trouble: worth another try when safe to repeat
BACKOFF_CAP = 60.0  # seconds; a job holds its lock while it waits, and the next run tries again anyway


def backoff(attempt: int, base: float = 2.0) -> float:
    """Exponential backoff with full jitter, so clients that failed together don't come back in step."""
    return random.uniform(0, min(BACKOFF_CAP, base * 2**attempt))


def retry_after(resp: httpx.Response) -> float | None:
    """Seconds to wait from a Retry-After header (seconds or an HTTP date); None when absent or unreadable."""
    value = (resp.headers.get("Retry-After") or "").strip()
    if value.isdigit():
        return float(value)
    try:
        return max(0.0, parsedate_to_datetime(value).timestamp() - time.time())
    except (TypeError, ValueError, IndexError):
        return None


def json_body(resp: httpx.Response) -> dict:
    """The response's JSON object, or {} when it has none (a gateway's HTML error page, an empty 204)."""
    try:
        data = resp.json() if resp.content else {}
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}
