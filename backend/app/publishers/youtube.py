"""YouTube Shorts publisher (our own Google Cloud project). Videos go out public.

Only drafts with a video of the owner's go out. YouTube files a vertical video of up to 3 minutes as a
Short by itself; there's no Shorts flag in the API. The upload is resumable: one call opens an upload
session, a second sends the file.
"""

import json
import time
import uuid
from collections.abc import Callable
from pathlib import Path

import httpx

from app import net
from app.publishers.base import SkipChannel, Transient

UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
PARTS = "snippet,status,paidProductPlacementDetails"
TITLE_MAX = 100  # characters
DESCRIPTION_MAX = 5000  # bytes
UPLOAD_TRIES = 3
PASSING = {"rateLimitExceeded", "userRateLimitExceeded"}
READABLE = {
    "quotaExceeded": "youtube: the daily upload quota is used up; it resets at midnight Pacific time",
    "uploadLimitExceeded": "youtube: the channel hit YouTube's daily upload limit; try again tomorrow",
    "rateLimitExceeded": "youtube: too many requests to YouTube right now; try publishing again in a few minutes",
    "userRateLimitExceeded": "youtube: too many requests to YouTube right now; try publishing again in a few minutes",
}


def _clean(text: str) -> str:
    return text.replace("<", "").replace(">", "")  # YouTube refuses both in titles and descriptions


def _cut_bytes(text: str, limit: int) -> str:
    return text.encode()[:limit].decode(errors="ignore")


class YouTubePublisher:
    channel, channel_code = "youtube", "yt"

    def __init__(self, get_token: Callable[[], str], enabled: bool, client: httpx.Client | None = None,
                 sleep: Callable[[float], None] = time.sleep):
        self.get_token, self.enabled, self.sleep = get_token, enabled, sleep
        self.client = client or httpx.Client(timeout=httpx.Timeout(30, write=600))

    def publish(self, text: str, image_url: str | None, files=None, title: str | None = None, **_) -> str:
        videos = [f for f in files or [] if f[0] == "video"]
        if not videos:
            raise SkipChannel("YouTube Shorts needs a video")
        if not self.enabled:
            return f"dry-run-{uuid.uuid4().hex[:8]}"
        _, path, ctype = videos[0]
        heading = _clean((title or "").strip() or text.strip().split("\n")[0]).strip()[:TITLE_MAX]
        body = {
            "snippet": {"title": heading, "description": _cut_bytes(_clean(text), DESCRIPTION_MAX), "categoryId": "22"},
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
            "paidProductPlacementDetails": {"hasPaidProductPlacement": True},  # affiliate posts are paid promotion
        }
        size = path.stat().st_size
        auth = {"Authorization": f"Bearer {self.get_token()}"}
        start = self.client.post(UPLOAD_URL, params={"uploadType": "resumable", "part": PARTS}, content=json.dumps(body),
                                 headers={**auth, "Content-Type": "application/json; charset=UTF-8",
                                          "X-Upload-Content-Length": str(size), "X-Upload-Content-Type": ctype})
        self._check(start)
        done = self._upload(start.headers["Location"], path, ctype, auth)
        self._check(done)
        return done.json()["id"]

    def _upload(self, url: str, path: Path, ctype: str, auth: dict) -> httpx.Response:
        """Send the file. When YouTube's side fails or the line drops, ask how much arrived and send the rest
        (Google's resumable-upload protocol), up to UPLOAD_TRIES times."""
        size, start = path.stat().st_size, 0
        for attempt in range(UPLOAD_TRIES):
            headers = {**auth, "Content-Type": ctype, "Content-Length": str(size - start)}
            if start:
                headers["Content-Range"] = f"bytes {start}-{size - 1}/{size}"
            try:
                with path.open("rb") as f:
                    f.seek(start)
                    resp = self.client.put(url, content=f, headers=headers)
                if resp.status_code not in net.TRANSIENT or attempt == UPLOAD_TRIES - 1:
                    return resp
                wait = net.retry_after(resp)
            except httpx.TransportError:
                if attempt == UPLOAD_TRIES - 1:
                    raise
                wait = None
            self.sleep(min(net.backoff(attempt) if wait is None else wait, net.BACKOFF_CAP))
            probe = self.client.put(url, headers={**auth, "Content-Range": f"bytes */{size}"})
            if probe.status_code != 308:
                return probe  # 200/201: it all arrived; anything else (404: the session is gone) is reported
            received = probe.headers.get("Range")  # "bytes=0-399"; absent when nothing arrived yet
            start = int(received.rsplit("-", 1)[1]) + 1 if received else 0
        raise AssertionError("unreachable")

    @staticmethod
    def _check(resp: httpx.Response) -> None:
        if resp.status_code < 400:
            return
        error = net.json_body(resp).get("error") or {}
        reasons = [e.get("reason") for e in error.get("errors") or []]
        for reason in reasons:
            if reason in READABLE:
                raise (Transient if reason in PASSING else RuntimeError)(READABLE[reason])
        error_type = Transient if resp.status_code in net.TRANSIENT else RuntimeError  # the upload never finished
        raise error_type(f"youtube upload failed: {error.get('message') or resp.status_code}")
