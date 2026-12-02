"""What each channel posts: the formats a person allows, best first.

A post uses the best allowed format the draft has (video, then a carousel of 2+ photos, then one photo,
then text). A draft with none of them skips that channel instead of going out in a format the person
turned off. Pinterest and YouTube accept one format each, so they have nothing to choose.
"""

from pathlib import Path

from app.store import Db
from app.store.users import get_setting, put_setting

ORDER = ("video", "carousel", "photo", "text")
SUPPORTED = {
    "telegram": ["video", "carousel", "photo", "text"],
    "instagram": ["video", "carousel", "photo"],
    "facebook": ["video", "photo", "text"],
    "threads": ["video", "carousel", "photo", "text"],
    "tiktok": ["video", "carousel", "photo"],
    "pinterest": ["photo"],
    "youtube": ["video"],
}
File = tuple[str, Path, str]


def allowed(db: Db, channel: str) -> list[str]:
    supported = SUPPORTED.get(channel, list(ORDER))
    saved = get_setting(db, "formats").get(channel)
    return [f for f in supported if f in saved] if saved else supported


def set_allowed(db: Db, channel: str, chosen: list[str]) -> list[str]:
    supported = SUPPORTED.get(channel)
    if supported is None:
        raise ValueError(f"unknown channel {channel!r}")
    if not chosen or any(f not in supported for f in chosen):
        raise ValueError(f"{channel} posts {', '.join(supported)}; choose at least one")
    put_setting(db, "formats", {**get_setting(db, "formats"), channel: [f for f in supported if f in chosen]})
    return allowed(db, channel)


def pick(files: list[File], image_url: str | None, allow: list[str]) -> tuple[str, list[File], str | None] | None:
    """(format, files to send, store image to send), or None when the draft has no allowed format."""
    videos = [f for f in files if f[0] == "video"]
    photos = [f for f in files if f[0] == "image"]
    for fmt in ORDER:
        if fmt not in allow:
            continue
        if fmt == "video" and videos:
            return fmt, videos[:1], None
        if fmt == "carousel" and len(photos) >= 2:
            return fmt, photos, None
        if fmt == "photo" and (photos or image_url):
            return fmt, photos[:1], image_url  # the store image stays as the channel's fallback
        if fmt == "text":
            return fmt, [], None
    return None
