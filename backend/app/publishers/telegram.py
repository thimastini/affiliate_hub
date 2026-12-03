import json
import logging
import time
import uuid
from collections.abc import Callable
from pathlib import Path

import httpx

from app import net
from app.publishers.base import Transient

log = logging.getLogger(__name__)

TELEGRAM_VIDEO_MAX = 50 * 1024 * 1024  # what a bot may send
RETRY_AFTER_MAX = 60  # seconds; a longer wait asked by Telegram fails the post instead (the job holds its lock)


class TelegramPublisher:
    channel = "telegram"
    channel_code = "tg"

    def __init__(self, token: str | None, chat_id: str | None, enabled: bool, client: httpx.Client | None = None,
                 sleep: Callable[[float], None] = time.sleep):
        self.token = token
        self.chat_id = chat_id
        self.enabled = enabled and bool(token and chat_id)
        self.client = client or httpx.Client(timeout=20)
        self.sleep = sleep

    def publish(self, text: str, image_url: str | None, files: list[tuple[str, Path, str]] | None = None) -> str:
        """files: the owner's uploads as (kind, path, content_type), video or cover photo first. A video wins;
        then the photos (an album when there are several); then the store's image URL; then text only."""
        if not self.enabled:
            log.info("telegram dry run (%d files):\n%s", len(files or []), text)
            return f"dry-run-{uuid.uuid4().hex[:12]}"
        # Bots can't send videos over Telegram's limit: the post then goes out with the photos.
        files = [f for f in (files or []) if f[0] != "video" or f[1].stat().st_size <= TELEGRAM_VIDEO_MAX]
        if files:
            return self._send_files(text, files)
        method, payload = (
            ("sendPhoto", {"photo": image_url, "caption": text})
            if image_url
            else ("sendMessage", {"text": text})
        )
        body = {"chat_id": self.chat_id, "parse_mode": "HTML", **payload}
        return self._send(method, lambda: self.client.post(f"https://api.telegram.org/bot{self.token}/{method}", json=body))

    def _send_files(self, text: str, files: list[tuple[str, Path, str]]) -> str:
        base = {"chat_id": self.chat_id, "parse_mode": "HTML"}
        videos = [f for f in files if f[0] == "video"]
        photos = [f for f in files if f[0] == "image"][:10]  # Telegram albums hold up to 10
        if videos:
            _, path, ctype = videos[0]
            method = "sendVideo"
            data = {**base, "caption": text, "supports_streaming": "true"}
            parts = {"video": (path, ctype)}
        elif len(photos) == 1:
            _, path, ctype = photos[0]
            method, data, parts = "sendPhoto", {**base, "caption": text}, {"photo": (path, ctype)}
        else:
            album = [
                {"type": "photo", "media": f"attach://p{i}", **({"caption": text, "parse_mode": "HTML"} if i == 0 else {})}
                for i in range(len(photos))
            ]
            method, data = "sendMediaGroup", {"chat_id": self.chat_id, "media": json.dumps(album)}
            parts = {f"p{i}": (p, c) for i, (_, p, c) in enumerate(photos)}

        def request() -> httpx.Response:  # files are opened per try, so a second try sends them in full
            upload = {field: (path.name, path.open("rb"), ctype) for field, (path, ctype) in parts.items()}
            try:
                return self.client.post(f"https://api.telegram.org/bot{self.token}/{method}", data=data, files=upload,
                                        timeout=120)
            finally:
                for _, handle, _ in upload.values():
                    handle.close()

        return self._send(method, request)

    def _send(self, method: str, request: Callable[[], httpx.Response]) -> str:
        """Send and return the message id. A 429 means Telegram didn't send it: wait the retry_after it gives, once."""
        for attempt in range(2):
            resp = request()
            body = net.json_body(resp)  # a gateway error page has no JSON
            if body.get("ok"):
                result = body["result"]
                return str((result[0] if isinstance(result, list) else result)["message_id"])  # albums return a list
            wait = (body.get("parameters") or {}).get("retry_after")
            if resp.status_code != 429 or attempt or not isinstance(wait, int) or wait > RETRY_AFTER_MAX:
                break
            self.sleep(wait)
        if (body.get("parameters") or {}).get("migrate_to_chat_id"):
            raise RuntimeError("telegram: the group became a supergroup and got a new address; connect it again in Ajustes")
        error = Transient if resp.status_code == 429 else RuntimeError  # a 429 was refused, not sent
        raise error(f"telegram {method} failed: {body.get('description') or f'HTTP {resp.status_code}'}")
