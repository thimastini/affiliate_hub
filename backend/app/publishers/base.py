from typing import Protocol


class Publisher(Protocol):
    channel: str
    channel_code: str  # short prefix used in sub-IDs, e.g. "tg"

    def publish(self, text: str, image_url: str | None) -> str:
        """Send the message and return the channel's post/message id."""
        ...
