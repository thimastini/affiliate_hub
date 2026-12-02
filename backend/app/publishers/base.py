from pathlib import Path
from typing import Protocol


class SkipChannel(Exception):
    """This draft has nothing this channel can post (e.g. TikTok without a video or photos)."""


class Publisher(Protocol):
    channel: str
    channel_code: str  # short prefix used in sub-IDs, e.g. "tg"

    def publish(self, text: str, image_url: str | None, files: list[tuple[str, Path, str]] | None = None,
                **extra: str) -> str:
        """Send the post and return the channel's post id. files: the owner's uploads. extra: fields a
        channel needs besides the text (Pinterest: title, link), from compose.for_channel."""
        ...
