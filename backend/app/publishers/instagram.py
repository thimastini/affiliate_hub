"""Instagram publisher (our own Meta app, Unified Login). Posts are public.

What goes out: the draft's video as a Reel; otherwise its photos (one photo, or a carousel of up to
20); otherwise the product photo. Meta downloads every file from a public URL, so the owner's uploads
are copied to the public link page first (services/bio.public_photo).
shortcut: Instagram takes JPEG photos and MP4/MOV videos only, so PNG/WebP photos and WebM videos
are left out; convert them on upload if that comes up.
"""

import time
import uuid
from collections.abc import Callable
from pathlib import Path

import httpx

from app import net
from app.publishers.base import SkipChannel, Transient
from app.services import meta
from app.services.meta import GRAPH, STATUS_WAITS

CAPTION_MAX = 2200
MAX_ITEMS = 20
VIDEO_TYPES = ("video/mp4", "video/quicktime")


class InstagramPublisher:
    channel, channel_code = "instagram", "ig"

    def __init__(self, get_token: Callable[[], str], user_id: str, enabled: bool,
                 public_url: Callable[[Path], str | None], client: httpx.Client | None = None,
                 sleep: Callable[[float], None] = time.sleep):
        self.get_token, self.user_id, self.enabled, self.public_url = get_token, user_id, enabled, public_url
        self.client = client or httpx.Client(timeout=60)
        self.sleep = sleep

    def publish(self, text: str, image_url: str | None, files=None, **_) -> str:
        files = files or []
        videos = [f for f in files if f[0] == "video" and f[2] in VIDEO_TYPES]
        photos = [f for f in files if f[0] == "image" and f[2] == "image/jpeg"][:MAX_ITEMS]
        if not (videos or photos or image_url):
            raise SkipChannel("no video, photo or product image for Instagram")
        if not self.enabled:
            return f"dry-run-{uuid.uuid4().hex[:8]}"
        self.token = self.get_token()
        caption = text[:CAPTION_MAX]
        if videos:
            container = self._create(media_type="REELS", video_url=self._public(videos[0][1]),
                                     caption=caption, share_to_feed="true")
        elif len(photos) > 1:
            children = [self._create(image_url=self._public(p[1]), is_carousel_item="true") for p in photos]
            for child in children:
                self._wait(child)
            container = self._create(media_type="CAROUSEL", children=",".join(children), caption=caption)
        else:
            container = self._create(image_url=self._public(photos[0][1]) if photos else image_url, caption=caption)
        self._wait(container)
        return self._post(f"{self.user_id}/media_publish", creation_id=container)["id"]

    def _public(self, path: Path) -> str:
        url = self.public_url(path)
        if not url:
            raise SkipChannel("Instagram needs a public address for the owner's files (link page folder not set)")
        return url

    def _create(self, **fields) -> str:
        return self._post(f"{self.user_id}/media", **fields)["id"]

    def _wait(self, container: str) -> None:
        """Meta processes uploads in the background; publishing works once the container is FINISHED. A check
        that fails on Meta's side or on the way is a read: it's just made again at the next step."""
        for wait in (*STATUS_WAITS, None):
            try:
                resp = self.client.get(f"{GRAPH}/{container}", params={"fields": "status_code", "access_token": self.token})
            except httpx.TransportError:
                resp = None
            if resp is not None and resp.status_code not in net.TRANSIENT:
                code = self._check(resp).get("status_code")
                if code in ("FINISHED", "PUBLISHED"):
                    return
                if code in ("ERROR", "EXPIRED"):
                    raise RuntimeError(f"instagram: media processing {code.lower()} (check the file's format and size)")
            if wait is None:
                break
            self.sleep(wait)
        raise Transient("instagram: media still processing after waiting; the hub tries again later")

    def _post(self, path: str, **fields) -> dict:
        return self._check(self.client.post(f"{GRAPH}/{path}", data={**fields, "access_token": self.token}))

    @staticmethod
    def _check(resp: httpx.Response) -> dict:
        return meta.check(resp, "instagram", "the Meta login was revoked; connect Instagram and Facebook again in Ajustes")
