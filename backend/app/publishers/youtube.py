"""YouTube Shorts publisher (our own Google Cloud project). Videos go out public.

Only drafts with a video of the owner's go out. YouTube files a vertical video of up to 3 minutes as a
Short by itself; there's no Shorts flag in the API. The upload is resumable: one call opens an upload
session, a second sends the file.
"""

import json
import uuid
from collections.abc import Callable

import httpx

from app.publishers.base import SkipChannel

UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
PARTS = "snippet,status,paidProductPlacementDetails"
TITLE_MAX = 100  # characters
DESCRIPTION_MAX = 5000  # bytes
READABLE = {
    "quotaExceeded": "youtube: the daily upload quota is used up; it resets at midnight Pacific time",
    "uploadLimitExceeded": "youtube: the channel hit YouTube's daily upload limit; try again tomorrow",
}


def _clean(text: str) -> str:
    return text.replace("<", "").replace(">", "")  # YouTube refuses both in titles and descriptions


def _cut_bytes(text: str, limit: int) -> str:
    return text.encode()[:limit].decode(errors="ignore")


class YouTubePublisher:
    channel, channel_code = "youtube", "yt"

    def __init__(self, get_token: Callable[[], str], enabled: bool, client: httpx.Client | None = None):
        self.get_token, self.enabled = get_token, enabled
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
        with path.open("rb") as f:
            done = self.client.put(start.headers["Location"], content=f,
                                   headers={**auth, "Content-Type": ctype, "Content-Length": str(size)})
        self._check(done)
        return done.json()["id"]

    @staticmethod
    def _check(resp: httpx.Response) -> None:
        if resp.status_code < 400:
            return
        error = (resp.json() if resp.content else {}).get("error") or {}
        reasons = [e.get("reason") for e in error.get("errors") or []]
        for reason in reasons:
            if reason in READABLE:
                raise RuntimeError(READABLE[reason])
        raise RuntimeError(f"youtube upload failed: {error.get('message') or resp.status_code}")
