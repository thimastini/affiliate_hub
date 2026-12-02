import json
import logging
import uuid
from pathlib import Path

import httpx

log = logging.getLogger(__name__)

TELEGRAM_VIDEO_MAX = 50 * 1024 * 1024  # what a bot may send


class TelegramPublisher:
    channel = "telegram"
    channel_code = "tg"

    def __init__(self, token: str | None, chat_id: str | None, enabled: bool, client: httpx.Client | None = None):
        self.token = token
        self.chat_id = chat_id
        self.enabled = enabled and bool(token and chat_id)
        self.client = client or httpx.Client(timeout=20)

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
        resp = self.client.post(
            f"https://api.telegram.org/bot{self.token}/{method}",
            json={"chat_id": self.chat_id, "parse_mode": "HTML", **payload},
        )
        return self._message_id(method, resp)

    def _send_files(self, text: str, files: list[tuple[str, Path, str]]) -> str:
        base = {"chat_id": self.chat_id, "parse_mode": "HTML"}
        videos = [f for f in files if f[0] == "video"]
        photos = [f for f in files if f[0] == "image"][:10]  # Telegram albums hold up to 10
        if videos:
            _, path, ctype = videos[0]
            method = "sendVideo"
            data = {**base, "caption": text, "supports_streaming": "true"}
            upload = {"video": (path.name, path.open("rb"), ctype)}
        elif len(photos) == 1:
            _, path, ctype = photos[0]
            method, data, upload = "sendPhoto", {**base, "caption": text}, {"photo": (path.name, path.open("rb"), ctype)}
        else:
            album = [
                {"type": "photo", "media": f"attach://p{i}", **({"caption": text, "parse_mode": "HTML"} if i == 0 else {})}
                for i in range(len(photos))
            ]
            method, data = "sendMediaGroup", {"chat_id": self.chat_id, "media": json.dumps(album)}
            upload = {f"p{i}": (p.name, p.open("rb"), c) for i, (_, p, c) in enumerate(photos)}
        try:
            resp = self.client.post(
                f"https://api.telegram.org/bot{self.token}/{method}", data=data, files=upload, timeout=120
            )
        finally:
            for _, handle, _ in upload.values():
                handle.close()
        return self._message_id(method, resp)

    @staticmethod
    def _message_id(method: str, resp: httpx.Response) -> str:
        body = resp.json()
        if not body.get("ok"):
            raise RuntimeError(f"telegram {method} failed: {body.get('description')}")
        result = body["result"]
        return str((result[0] if isinstance(result, list) else result)["message_id"])  # albums return a list
