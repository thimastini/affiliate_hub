"""Facebook Page publisher (our own Meta app, the shared Meta login). Posts are public.

What goes out, by what the chosen format left (services/formats.pick): a video becomes a Reel; a photo (the
owner's, or the product's) becomes a photo post; nothing becomes a text post with the tracked link.
Meta downloads files from a public URL, so the owner's uploads are copied to the public link page first.
Reels: three calls (start, upload by file_url, finish); Meta allows 30 API Reels per Page per 24 hours.
"""

import uuid
from collections.abc import Callable
from pathlib import Path

import httpx

from app.publishers.base import SkipChannel
from app.services.meta import GRAPH, VERSION

VIDEO_TYPES = ("video/mp4", "video/quicktime")
UPLOAD = f"https://rupload.facebook.com/video-upload/{VERSION}"


class FacebookPublisher:
    channel, channel_code = "facebook", "fb"

    def __init__(self, get_page: Callable[[], tuple[str, str]], enabled: bool,
                 public_url: Callable[[Path], str | None], client: httpx.Client | None = None):
        self.get_page, self.enabled, self.public_url = get_page, enabled, public_url
        self.client = client or httpx.Client(timeout=60)

    def publish(self, text: str, image_url: str | None, files=None, link: str | None = None, **_) -> str:
        files = files or []
        videos = [f for f in files if f[0] == "video" and f[2] in VIDEO_TYPES]
        photos = [f for f in files if f[0] == "image"]
        if files and not (videos or photos):
            raise SkipChannel("no video or photo Facebook can take")
        if not self.enabled:
            return f"dry-run-{uuid.uuid4().hex[:8]}"
        self.page_id, self.token = self.get_page()
        if videos:
            return self._reel(self._public(videos[0][1]), text)
        if photos or image_url:
            url = self._public(photos[0][1]) if photos else image_url
            data = self._post(f"{GRAPH}/{self.page_id}/photos", url=url, caption=text, published="true")
            return data.get("post_id") or data["id"]
        return self._post(f"{GRAPH}/{self.page_id}/feed", message=text, **({"link": link} if link else {}))["id"]

    def _reel(self, video_url: str, text: str) -> str:
        start = self._post(f"{GRAPH}/{self.page_id}/video_reels", upload_phase="start")
        video_id = start["video_id"]
        self._check(self.client.post(f"{UPLOAD}/{video_id}",
                                     headers={"Authorization": f"OAuth {self.token}", "file_url": video_url}))
        self._post(f"{GRAPH}/{self.page_id}/video_reels", upload_phase="finish", video_id=video_id,
                   video_state="PUBLISHED", description=text)
        return video_id

    def _public(self, path: Path) -> str:
        url = self.public_url(path)
        if not url:
            raise SkipChannel("Facebook needs a public address for the owner's files (link page folder not set)")
        return url

    def _post(self, endpoint: str, **fields) -> dict:
        return self._check(self.client.post(endpoint, data={**fields, "access_token": self.token}))

    @staticmethod
    def _check(resp: httpx.Response) -> dict:
        data = resp.json() if resp.content else {}
        if resp.status_code >= 400 or "error" in data:
            err = data.get("error") or {}
            if err.get("code") == 190:  # the token was revoked or the person removed the app
                raise RuntimeError("facebook: the Meta login was revoked; connect Instagram and Facebook again in Ajustes")
            raise RuntimeError(f"facebook: {err.get('error_user_msg') or err.get('message') or resp.status_code}")
        return data
