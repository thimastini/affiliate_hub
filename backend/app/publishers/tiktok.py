"""TikTok publisher (our own TikTok app). See services/tiktok.py for the two modes.

Both post the draft's video when it has one, otherwise its photos as a carousel. Drafts with neither
skip TikTok. TikTok's API drops line breaks, so captions are sent on one line.
"""

import logging
import math
import time
import uuid
from collections.abc import Callable
from pathlib import Path

import httpx

from app import net
from app.publishers.base import SkipChannel, Transient

log = logging.getLogger(__name__)

API = "https://open.tiktokapis.com/v2"
CHUNK = 10 * 1024 * 1024  # TikTok chunks: 5-64 MB each, the last one may hold the remainder (up to 128 MB)
WHOLE_MAX = 64 * 1024 * 1024  # up to this, a video goes as one piece
CHUNK_TRIES = 3
# TikTok's limits, in words the person can act on (Content Posting API reference).
LIMITS = {
    "rate_limit_exceeded": "tiktok: TikTok's rate limit was reached; the next post will try again",
    "spam_risk_too_many_posts": "tiktok: the account hit TikTok's daily post limit; try again tomorrow",
}
MAX_PHOTOS = 35
PHOTO_TITLE_MAX = 90


def one_line(text: str) -> str:
    return " ".join(text.split())


def chunk_plan(size: int) -> tuple[int, int]:
    """(chunk_size, total_chunk_count) per TikTok's media transfer rules: the count is size // chunk_size, at
    least 1, so a video smaller than one chunk goes whole (anything up to 64 MB may)."""
    if size <= WHOLE_MAX:
        return size, 1
    return CHUNK, size // CHUNK  # the last chunk takes the rest


def _split(files: list[tuple[str, Path, str]]):
    videos = [f for f in files if f[0] == "video"]
    photos = [f for f in files if f[0] == "image"][:MAX_PHOTOS]
    return videos, photos


# Direct posts from an unaudited app must be "Only me"; TikTok rejects branded content on private posts,
# so the owner turns on "Divulgação de conteúdo" when making the post public in the app.
PRIVATE = {"privacy_level": "SELF_ONLY", "brand_content_toggle": False, "brand_organic_toggle": False}


class TikTokInboxPublisher:
    """Our own TikTok app. Inbox: sends the media as a draft to finish in the app. direct=True: posts it to
    the profile as "Only me" (unaudited apps can't post publicly); the owner makes it public in the app."""

    channel, channel_code = "tiktok", "tt"

    def __init__(self, get_token: Callable[[], str], enabled: bool, photo_url: Callable[[Path], str | None],
                 client: httpx.Client | None = None, direct: bool = False, sleep: Callable[[float], None] = time.sleep):
        self.get_token, self.enabled, self.photo_url, self.direct = get_token, enabled, photo_url, direct
        self.client = client or httpx.Client(timeout=120)
        self.sleep = sleep

    def publish(self, text: str, image_url: str | None, files: list[tuple[str, Path, str]] | None = None,
                title: str = "", **_: str) -> str:
        videos, photos = _split(files or [])
        if not videos and not photos:
            raise SkipChannel("no video or photos for TikTok")
        if not self.enabled:
            log.info("tiktok inbox dry run: %s", title)
            return f"dry-run-{uuid.uuid4().hex[:12]}"
        headers = {"Authorization": f"Bearer {self.get_token()}", "Content-Type": "application/json; charset=UTF-8"}
        if self.direct:
            options = self._call("post/publish/creator_info/query/", {}, headers).get("privacy_level_options", [])
            if "SELF_ONLY" not in options:
                raise RuntimeError("tiktok: this account can't post privately; set the TikTok account to private")
        if videos:
            return self._video(videos[0][1], videos[0][2], headers, text)
        urls = [u for u in (self.photo_url(p) for _, p, _ in photos) if u]
        if not urls:
            raise SkipChannel("photos need a public address for TikTok (link page folder not set)")
        post_info = {"title": one_line(title)[:PHOTO_TITLE_MAX], "description": one_line(text)[:4000]}
        body = {
            "post_info": {**post_info, **PRIVATE} if self.direct else post_info,
            "source_info": {"source": "PULL_FROM_URL", "photo_cover_index": 0, "photo_images": urls},
            "post_mode": "DIRECT_POST" if self.direct else "MEDIA_UPLOAD",
            "media_type": "PHOTO",
        }
        data = self._call("post/publish/content/init/", body, headers)
        return data["publish_id"]

    def _video(self, path: Path, ctype: str, headers: dict, text: str) -> str:
        size = path.stat().st_size
        chunk_size, count = chunk_plan(size)
        body = {"source_info": {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": chunk_size,
                                "total_chunk_count": count}}
        if self.direct:
            body["post_info"] = {"title": one_line(text)[:2200], **PRIVATE}
        data = self._call("post/publish/video/init/" if self.direct else "post/publish/inbox/video/init/", body, headers)
        with path.open("rb") as f:
            for i in range(count):
                start = i * chunk_size
                end = size - 1 if i == count - 1 else start + chunk_size - 1  # the last chunk takes the rest
                f.seek(start)
                part = f.read(end - start + 1)
                headers = {"Content-Type": ctype, "Content-Length": str(len(part)), "Content-Range": f"bytes {start}-{end}/{size}"}
                self._put_chunk(data["upload_url"], part, headers, f"{i + 1}/{count}")
        return data["publish_id"]

    def _put_chunk(self, url: str, part: bytes, headers: dict, which: str) -> None:
        """The same bytes at the same range: safe to send again when TikTok's side fails or the line drops."""
        for attempt in range(CHUNK_TRIES):
            last = attempt == CHUNK_TRIES - 1
            try:
                resp = self.client.put(url, content=part, headers=headers)
            except httpx.TransportError:
                if last:
                    raise
                self.sleep(net.backoff(attempt))
                continue
            if resp.status_code < 400:
                return
            if last or not (resp.status_code == 429 or resp.status_code in net.TRANSIENT):
                raise Transient(f"tiktok upload chunk {which} failed ({resp.status_code})")  # nothing published yet
            self.sleep(min(net.retry_after(resp) or net.backoff(attempt), net.BACKOFF_CAP))

    def _call(self, path: str, body: dict, headers: dict) -> dict:
        resp = self.client.post(f"{API}/{path}", json=body, headers=headers)
        payload = net.json_body(resp)
        error = payload.get("error") or {}
        if resp.status_code >= 400 or error.get("code") not in (None, "ok"):
            if error.get("code") == "unaudited_client_can_only_post_to_private_accounts":
                raise RuntimeError("tiktok: set your TikTok account to private; unaudited apps can only post to private accounts")
            if error.get("code") in LIMITS:
                raise (Transient if error["code"] == "rate_limit_exceeded" else RuntimeError)(LIMITS[error["code"]])
            detail = " ".join(str(x) for x in (error.get("code"), error.get("message")) if x) or resp.status_code
            raise RuntimeError(f"tiktok {path} failed: {detail}")
        return payload["data"]

