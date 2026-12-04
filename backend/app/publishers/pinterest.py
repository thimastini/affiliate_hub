"""Pinterest pins through API v5, with the person's own login. Sandbox (api-sandbox.pinterest.com) until
Standard access is approved: sandbox pins are visible only to their owner. Field limits from the
pins/create reference (Dec 2026)."""

import base64
import logging
import uuid
from collections.abc import Callable
from pathlib import Path

import httpx

from app.publishers.base import Transient

log = logging.getLogger(__name__)

SANDBOX = "https://api-sandbox.pinterest.com/v5"
PRODUCTION = "https://api.pinterest.com/v5"
LIMITS = {"title": 100, "description": 800, "link": 2048, "alt_text": 500}


def unauthorized_reason(resp: httpx.Response) -> str:
    """Pinterest's 401s: code 3 means the app itself isn't approved yet (Trial access pending)."""
    try:
        code = resp.json().get("code")
    except ValueError:
        code = None
    if code == 3:
        return "pinterest: the app isn't approved yet (Trial access pending); calls work once Pinterest approves it"
    return "pinterest: the login expired or was revoked; connect it again in Ajustes"


class PinterestPublisher:
    channel = "pinterest"
    channel_code = "pin"

    def __init__(self, get_token: Callable[[], str], board_id: str | None, enabled: bool, sandbox: bool = True,
                 client: httpx.Client | None = None):
        self.get_token, self.board_id, self.sandbox = get_token, board_id, sandbox
        self.enabled = enabled and bool(board_id)
        self.base = SANDBOX if sandbox else PRODUCTION
        self.client = client or httpx.Client(timeout=60)

    def publish(self, text: str, image_url: str | None, files: list[tuple[str, Path, str]] | None = None,
                title: str = "", link: str = "") -> str:
        """text is the pin description. A pin needs a photo: the owner's cover photo, else the store image."""
        if not self.enabled:
            log.info("pinterest dry run: %s | %s", title, link)
            return f"dry-run-{uuid.uuid4().hex[:12]}"
        # Pinterest takes only JPG and PNG as base64; anything else falls back to the store image.
        photo = next(((p, c) for kind, p, c in (files or []) if kind == "image" and c in ("image/jpeg", "image/png")), None)
        if photo:
            path, ctype = photo
            media = {"source_type": "image_base64", "content_type": ctype,
                     "data": base64.b64encode(path.read_bytes()).decode()}
        elif image_url:
            media = {"source_type": "image_url", "url": image_url}
        else:
            raise RuntimeError("pinterest: a pin needs a photo; upload one or use a product with an image")
        body = {
            "board_id": self.board_id,
            "title": title[: LIMITS["title"]],
            "description": text[: LIMITS["description"]],
            "link": link[: LIMITS["link"]],
            "alt_text": title[: LIMITS["alt_text"]],
            "media_source": media,
        }
        resp = self.client.post(f"{self.base}/pins", json=body, headers={"Authorization": f"Bearer {self.get_token()}"})
        if resp.status_code == 401:
            raise RuntimeError(unauthorized_reason(resp))
        if resp.status_code == 429:  # turned away for rate, so not made: the next post tries again
            raise Transient("pinterest: Pinterest's rate limit was reached; the next post will try again")
        if resp.status_code == 403 and "PINNER_DATA_ACCESS_DENIED" in resp.text:
            raise RuntimeError("pinterest: this account can't be used by the app yet; switch it to a Pinterest business account")
        if resp.status_code >= 400:
            try:
                detail = resp.json().get("message", resp.text[:200])
            except ValueError:
                detail = resp.text[:200]
            raise RuntimeError(f"pinterest create pin failed ({resp.status_code}): {detail}")
        pin_id = str(resp.json()["id"])
        # A sandbox pin is visible only to its owner: it counts as simulated ("dry-run-", services/demo.SIMULATED),
        # so it stays off the link page and doesn't mark the product as published.
        return f"dry-run-sandbox-{pin_id}" if self.sandbox else pin_id
