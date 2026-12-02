"""Threads publisher (our own Meta app's Threads use case). Posts are public.

What goes out, by what the chosen format left (services/formats.pick): a video; a carousel of 2 to 20
photos; one photo (the owner's or the product's); or text with a link preview. Threads downloads files
from a public URL, so the owner's uploads are copied to the public link page first.
Each post is a container: create it, wait until Threads says FINISHED, then publish it.
"""

import time
import uuid
from collections.abc import Callable
from pathlib import Path

import httpx

from app.publishers.base import SkipChannel
from app.services.threads import GRAPH

MAX_ITEMS = 20
VIDEO_TYPES = ("video/mp4", "video/quicktime")
IMAGE_TYPES = ("image/jpeg", "image/png")


class ThreadsPublisher:
    channel, channel_code = "threads", "th"

    def __init__(self, get_account: Callable[[], tuple[str, str]], enabled: bool,
                 public_url: Callable[[Path], str | None], client: httpx.Client | None = None,
                 poll_seconds: float = 10, poll_tries: int = 30, sleep: Callable[[float], None] = time.sleep):
        self.get_account, self.enabled, self.public_url = get_account, enabled, public_url
        self.client = client or httpx.Client(timeout=60)
        self.poll_seconds, self.poll_tries, self.sleep = poll_seconds, poll_tries, sleep

    def publish(self, text: str, image_url: str | None, files=None, link: str | None = None, **_) -> str:
        files = files or []
        videos = [f for f in files if f[0] == "video" and f[2] in VIDEO_TYPES]
        photos = [f for f in files if f[0] == "image" and f[2] in IMAGE_TYPES][:MAX_ITEMS]
        if files and not (videos or photos):
            raise SkipChannel("no video or photo Threads can take")
        if not self.enabled:
            return f"dry-run-{uuid.uuid4().hex[:8]}"
        self.user_id, self.token = self.get_account()
        if videos:
            container = self._create(media_type="VIDEO", video_url=self._public(videos[0][1]), text=text)
        elif len(photos) > 1:
            children = [self._create(media_type="IMAGE", image_url=self._public(p[1]), is_carousel_item="true")
                        for p in photos]
            for child in children:
                self._wait(child)
            container = self._create(media_type="CAROUSEL", children=",".join(children), text=text)
        elif photos or image_url:
            url = self._public(photos[0][1]) if photos else image_url
            container = self._create(media_type="IMAGE", image_url=url, text=text)
        else:
            container = self._create(media_type="TEXT", text=text, **({"link_attachment": link} if link else {}))
        self._wait(container)
        return self._post(f"{self.user_id}/threads_publish", creation_id=container)["id"]

    def _public(self, path: Path) -> str:
        url = self.public_url(path)
        if not url:
            raise SkipChannel("Threads needs a public address for the owner's files (link page folder not set)")
        return url

    def _create(self, **fields) -> str:
        return self._post(f"{self.user_id}/threads", **fields)["id"]

    def _wait(self, container: str) -> None:
        for _ in range(self.poll_tries):
            status = self._check(self.client.get(f"{GRAPH}/{container}", params={
                "fields": "status,error_message", "access_token": self.token}))
            code = status.get("status")
            if code in ("FINISHED", "PUBLISHED"):
                return
            if code in ("ERROR", "EXPIRED"):
                raise RuntimeError(f"threads: media processing {code.lower()}: {status.get('error_message') or 'check the file'}")
            self.sleep(self.poll_seconds)
        raise RuntimeError("threads: media still processing after waiting; try publishing again")

    def _post(self, path: str, **fields) -> dict:
        return self._check(self.client.post(f"{GRAPH}/{path}", data={**fields, "access_token": self.token}))

    @staticmethod
    def _check(resp: httpx.Response) -> dict:
        data = resp.json() if resp.content else {}
        if resp.status_code >= 400 or "error" in data:
            err = data.get("error") or {}
            if err.get("code") == 190:  # the token was revoked or the person removed the app
                raise RuntimeError("threads: the Threads login was revoked; connect Threads again in Ajustes")
            raise RuntimeError(f"threads: {err.get('error_user_msg') or err.get('message') or resp.status_code}")
        return data
