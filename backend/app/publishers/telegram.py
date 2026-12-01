import logging
import uuid

import httpx

log = logging.getLogger(__name__)


class TelegramPublisher:
    channel = "telegram"
    channel_code = "tg"

    def __init__(self, token: str | None, chat_id: str | None, enabled: bool, client: httpx.Client | None = None):
        self.token = token
        self.chat_id = chat_id
        self.enabled = enabled and bool(token and chat_id)
        self.client = client or httpx.Client(timeout=20)

    def publish(self, text: str, image_url: str | None) -> str:
        if not self.enabled:
            log.info("telegram dry run:\n%s", text)
            return f"dry-run-{uuid.uuid4().hex[:12]}"
        method, payload = (
            ("sendPhoto", {"photo": image_url, "caption": text})
            if image_url
            else ("sendMessage", {"text": text})
        )
        resp = self.client.post(
            f"https://api.telegram.org/bot{self.token}/{method}",
            json={"chat_id": self.chat_id, "parse_mode": "HTML", **payload},
        )
        body = resp.json()
        if not body.get("ok"):
            raise RuntimeError(f"telegram {method} failed: {body.get('description')}")
        return str(body["result"]["message_id"])
