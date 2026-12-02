from pathlib import Path
from typing import Protocol


class Publisher(Protocol):
    channel: str
    channel_code: str  # short prefix used in sub-IDs, e.g. "tg"

    def publish(self, text: str, image_url: str | None, files: list[tuple[str, Path, str]] | None = None) -> str:
        """Send the message and return the channel's post/message id. files: the owner's uploads."""
        ...
