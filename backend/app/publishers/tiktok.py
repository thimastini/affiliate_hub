"""TikTok publishers. See services/tiktok.py for the two modes and why there are two.

Both post the draft's video when it has one, otherwise its photos as a carousel. Drafts with neither
skip TikTok. TikTok's API drops line breaks, so captions are sent on one line.
"""

import logging
import math
import uuid
from collections.abc import Callable
from pathlib import Path

import httpx

from app.publishers.base import SkipChannel

log = logging.getLogger(__name__)

API = "https://open.tiktokapis.com/v2"
UPLOAD_POST = "https://api.upload-post.com/api"
CHUNK = 10 * 1024 * 1024  # TikTok chunks: 5-64 MB each, the last one may hold the remainder (up to 128 MB)
MAX_PHOTOS = 35
PHOTO_TITLE_MAX = 90


def one_line(text: str) -> str:
    return " ".join(text.split())


def chunk_plan(size: int) -> tuple[int, int]:
    """(chunk_size, total_chunk_count) per TikTok's media transfer rules."""
    if size < 5 * 1024 * 1024:
        return size, 1  # small files go whole
    count = max(1, size // CHUNK)
    return CHUNK, count


def _split(files: list[tuple[str, Path, str]]):
    videos = [f for f in files if f[0] == "video"]
    photos = [f for f in files if f[0] == "image"][:MAX_PHOTOS]
    return videos, photos


class TikTokInboxPublisher:
    """Our own TikTok app: sends the media to the owner's TikTok inbox as a draft to finish in the app."""

    channel, channel_code = "tiktok", "tt"

    def __init__(self, get_token: Callable[[], str], enabled: bool, photo_url: Callable[[Path], str | None],
                 client: httpx.Client | None = None):
        self.get_token, self.enabled, self.photo_url = get_token, enabled, photo_url
        self.client = client or httpx.Client(timeout=120)

    def publish(self, text: str, image_url: str | None, files: list[tuple[str, Path, str]] | None = None,
                title: str = "", **_: str) -> str:
        videos, photos = _split(files or [])
        if not videos and not photos:
            raise SkipChannel("no video or photos for TikTok")
        if not self.enabled:
            log.info("tiktok inbox dry run: %s", title)
            return f"dry-run-{uuid.uuid4().hex[:12]}"
        headers = {"Authorization": f"Bearer {self.get_token()}", "Content-Type": "application/json; charset=UTF-8"}
        if videos:
            return self._video(videos[0][1], videos[0][2], headers)
        urls = [u for u in (self.photo_url(p) for _, p, _ in photos) if u]
        if not urls:
            raise SkipChannel("photos need a public address for TikTok (link page folder not set)")
        body = {
            "post_info": {"title": one_line(title)[:PHOTO_TITLE_MAX], "description": one_line(text)[:4000]},
            "source_info": {"source": "PULL_FROM_URL", "photo_cover_index": 0, "photo_images": urls},
            "post_mode": "MEDIA_UPLOAD",
            "media_type": "PHOTO",
        }
        data = self._call("post/publish/content/init/", body, headers)
        return data["publish_id"]

    def _video(self, path: Path, ctype: str, headers: dict) -> str:
        size = path.stat().st_size
        chunk_size, count = chunk_plan(size)
        body = {"source_info": {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": chunk_size,
                                "total_chunk_count": count}}
        data = self._call("post/publish/inbox/video/init/", body, headers)
        with path.open("rb") as f:
            for i in range(count):
                start = i * chunk_size
                end = size - 1 if i == count - 1 else start + chunk_size - 1  # the last chunk takes the rest
                f.seek(start)
                part = f.read(end - start + 1)
                resp = self.client.put(data["upload_url"], content=part, headers={
                    "Content-Type": ctype, "Content-Length": str(len(part)),
                    "Content-Range": f"bytes {start}-{end}/{size}",
                })
                if resp.status_code >= 400:
                    raise RuntimeError(f"tiktok upload chunk {i + 1}/{count} failed ({resp.status_code})")
        return data["publish_id"]

    def _call(self, path: str, body: dict, headers: dict) -> dict:
        resp = self.client.post(f"{API}/{path}", json=body, headers=headers)
        payload = resp.json() if resp.content else {}
        error = payload.get("error") or {}
        if resp.status_code >= 400 or error.get("code") not in (None, "ok"):
            raise RuntimeError(f"tiktok {path} failed: {error.get('message') or error.get('code') or resp.status_code}")
        return payload["data"]


class UploadPostPublisher:
    """Upload-Post's audited TikTok app: publishes publicly, with TikTok's paid-partnership label on."""

    channel, channel_code = "tiktok", "tt"

    def __init__(self, api_key: str | None, user: str | None, enabled: bool, client: httpx.Client | None = None):
        self.api_key, self.user = api_key, user
        self.enabled = enabled and bool(api_key and user)
        self.client = client or httpx.Client(timeout=300)

    def publish(self, text: str, image_url: str | None, files: list[tuple[str, Path, str]] | None = None,
                title: str = "", **_: str) -> str:
        videos, photos = _split(files or [])
        if not videos and not photos:
            raise SkipChannel("no video or photos for TikTok")
        if not self.enabled:
            log.info("upload-post dry run: %s", title)
            return f"dry-run-{uuid.uuid4().hex[:12]}"
        request_id = f"hub-{uuid.uuid4().hex}"
        fields = {"user": self.user, "platform[]": "tiktok", "async_upload": "true", "request_id": request_id,
                  # Affiliate posts are advertising (CONAR): TikTok's "paid partnership" label.
                  "brand_content_toggle": "true"}
        handles = []
        try:
            if videos:
                _, path, ctype = videos[0]
                handles.append(path.open("rb"))
                fields["tiktok_title"] = one_line(text)[:2200]
                upload = [("video", (path.name, handles[0], ctype))]
                endpoint = "upload"
            else:
                fields.update(tiktok_title=one_line(title)[:PHOTO_TITLE_MAX], tiktok_description=one_line(text)[:4000],
                              auto_add_music="true")
                upload = []
                for _, path, ctype in photos:
                    handles.append(path.open("rb"))
                    upload.append(("photos[]", (path.name, handles[-1], ctype)))
                endpoint = "upload_photos"
            resp = self.client.post(f"{UPLOAD_POST}/{endpoint}", data=fields, files=upload,
                                    headers={"Authorization": f"Apikey {self.api_key}"})
        finally:
            for h in handles:
                h.close()
        payload = resp.json() if resp.content else {}
        result = (payload.get("results") or {}).get("tiktok") or {}
        if resp.status_code >= 400 or payload.get("success") is False or result.get("success") is False:
            raise RuntimeError(f"upload-post failed: {result.get('error') or payload.get('message') or resp.status_code}")
        return payload.get("request_id") or result.get("post_id") or request_id
