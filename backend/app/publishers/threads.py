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

from app import net
from app.publishers.base import SkipChannel, Transient
from app.services import meta
from app.services.meta import STATUS_WAITS
from app.services.threads import GRAPH

MAX_ITEMS = 20
VIDEO_TYPES = ("video/mp4", "video/quicktime")
IMAGE_TYPES = ("image/jpeg", "image/png")


class ThreadsPublisher:
    channel, channel_code = "threads", "th"

    def __init__(self, get_account: Callable[[], tuple[str, str]], enabled: bool,
                 public_url: Callable[[Path], str | None], client: httpx.Client | None = None,
                 sleep: Callable[[float], None] = time.sleep):
        self.get_account, self.enabled, self.public_url = get_account, enabled, public_url
        self.client = client or httpx.Client(timeout=60)
        self.sleep = sleep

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
        """Checked like Instagram's uploads (services/meta.STATUS_WAITS); a failed check is made again."""
        for wait in (*STATUS_WAITS, None):
            try:
                resp = self.client.get(f"{GRAPH}/{container}", params={"fields": "status,error_message",
                                                                       "access_token": self.token})
            except httpx.TransportError:
                resp = None
            if resp is not None and resp.status_code not in net.TRANSIENT:
                status = self._check(resp)
                code = status.get("status")
                if code in ("FINISHED", "PUBLISHED"):
                    return
                if code in ("ERROR", "EXPIRED"):
                    raise RuntimeError(f"threads: media processing {code.lower()}: {status.get('error_message') or 'check the file'}")
            if wait is None:
                break
            self.sleep(wait)
        raise Transient("threads: media still processing after waiting; the hub tries again later")

    def _post(self, path: str, **fields) -> dict:
        return self._check(self.client.post(f"{GRAPH}/{path}", data={**fields, "access_token": self.token}))

    @staticmethod
    def _check(resp: httpx.Response) -> dict:
        return meta.check(resp, "threads", "the Threads login was revoked; connect Threads again in Ajustes")
