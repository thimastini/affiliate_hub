"""Helpers for calling outside APIs the way their docs ask (app/net.py)."""

from datetime import UTC, datetime, timedelta
from email.utils import format_datetime

import httpx

from app import net


def test_retry_after_reads_seconds_and_dates():
    assert net.retry_after(httpx.Response(429, headers={"Retry-After": "7"})) == 7
    later = format_datetime(datetime.now(UTC) + timedelta(seconds=30), usegmt=True)
    assert 25 < net.retry_after(httpx.Response(503, headers={"Retry-After": later})) <= 30
    assert net.retry_after(httpx.Response(429)) is None
    assert net.retry_after(httpx.Response(429, headers={"Retry-After": "soon"})) is None


def test_backoff_grows_and_is_jittered_within_the_cap():
    for attempt in range(8):
        assert 0 <= net.backoff(attempt) <= min(net.BACKOFF_CAP, 2 * 2**attempt)


def test_error_pages_that_arent_json_read_as_empty():
    assert net.json_body(httpx.Response(502, text="<html>Bad Gateway</html>")) == {}
    assert net.json_body(httpx.Response(200, json=[1])) == {}
    assert net.json_body(httpx.Response(204)) == {}
    assert net.json_body(httpx.Response(200, json={"a": 1})) == {"a": 1}
