"""Photos and videos the owner uploads for a draft.

Files are checked by their first bytes, not by the name or the browser's Content-Type, and stored under
a random server-chosen name, so an upload can't pick its own path or pretend to be HTML or SVG.
"""

import os
import secrets
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import DraftMedia

IMAGE_MAX = 10 * 1024 * 1024  # Telegram's limit for photos sent by bots
VIDEO_MAX = 300 * 1024 * 1024
TELEGRAM_VIDEO_MAX = 50 * 1024 * 1024  # bots can't send bigger videos; the post then goes out with the photos
MAX_IMAGES = 12


class MediaRejected(Exception):
    """The upload isn't a supported photo or video, or is too big."""


@dataclass(frozen=True)
class Sniffed:
    kind: str
    content_type: str
    ext: str


def sniff(head: bytes) -> Sniffed | None:
    if head[:3] == b"\xff\xd8\xff":
        return Sniffed("image", "image/jpeg", "jpg")
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        return Sniffed("image", "image/png", "png")
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return Sniffed("image", "image/webp", "webp")
    if head[4:8] == b"ftyp":
        brand = head[8:12]
        if brand in (b"heic", b"heix", b"mif1", b"msf1", b"avif"):
            return None  # HEIC/AVIF stills: browsers and Telegram don't all show them
        if brand == b"qt  ":
            return Sniffed("video", "video/quicktime", "mov")
        return Sniffed("video", "video/mp4", "mp4")
    if head[:4] == b"\x1a\x45\xdf\xa3":
        return Sniffed("video", "video/webm", "webm")
    return None


def media_root() -> Path:
    return Path(get_settings().media_dir)


def path_of(m: DraftMedia) -> Path:
    root = media_root().resolve()
    p = (root / m.stored_name).resolve()
    if root not in p.parents:  # stored names are ours, but never trust a path blindly
        raise MediaRejected("invalid stored path")
    return p


def clean_name(name: str) -> str:
    keep = "".join(c for c in name if c.isalnum() or c in " ._-()").strip()
    return keep[:120] or "arquivo"


async def save_upload(session: Session, draft_id: int, chunks, original_name: str) -> DraftMedia:
    """Stream an upload to disk, checking type and size as it arrives."""
    folder = media_root() / str(draft_id)
    folder.mkdir(parents=True, exist_ok=True)
    tmp = folder / f".upload-{secrets.token_hex(8)}"
    size, kind, head = 0, None, b""
    try:
        with tmp.open("wb") as f:
            async for chunk in chunks:
                if kind is None:
                    head += chunk
                    if len(head) < 16:
                        continue
                    kind = sniff(head)
                    if kind is None:
                        raise MediaRejected("Envie fotos JPG, PNG ou WebP, ou vídeos MP4, MOV ou WebM.")
                    chunk, head = head, b""
                size += len(chunk)
                limit = IMAGE_MAX if kind.kind == "image" else VIDEO_MAX
                if size > limit:
                    raise MediaRejected(f"Arquivo grande demais: o limite é {limit // (1024 * 1024)} MB.")
                f.write(chunk)
        if kind is None:
            kind = sniff(head)
            if kind is None or not head:
                raise MediaRejected("Envie fotos JPG, PNG ou WebP, ou vídeos MP4, MOV ou WebM.")
            tmp.write_bytes(head)
            size = len(head)
        if kind.kind == "image":
            count = session.scalar(
                select(func.count(DraftMedia.id)).where(DraftMedia.draft_id == draft_id, DraftMedia.kind == "image")
            )
            if count >= MAX_IMAGES:
                raise MediaRejected(f"No máximo {MAX_IMAGES} fotos por rascunho.")
        stored = f"{draft_id}/{secrets.token_hex(16)}.{kind.ext}"
        os.replace(tmp, media_root() / stored)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    position = 0
    if kind.kind == "image":
        position = (session.scalar(
            select(func.max(DraftMedia.position)).where(DraftMedia.draft_id == draft_id, DraftMedia.kind == "image")
        ) or 0) + 1
    else:  # one video per draft: a new one replaces the old
        for old in session.scalars(select(DraftMedia).where(DraftMedia.draft_id == draft_id, DraftMedia.kind == "video")):
            delete(session, old, commit=False)
    m = DraftMedia(draft_id=draft_id, kind=kind.kind, content_type=kind.content_type, size=size,
                   stored_name=stored, original_name=clean_name(original_name), position=position)
    session.add(m)
    session.commit()
    return m


def delete(session: Session, m: DraftMedia, commit: bool = True) -> None:
    try:
        path_of(m).unlink(missing_ok=True)
    except MediaRejected:
        pass
    session.delete(m)
    if commit:
        session.commit()


def for_draft(session: Session, draft_id: int) -> list[DraftMedia]:
    return list(session.scalars(
        select(DraftMedia).where(DraftMedia.draft_id == draft_id).order_by(DraftMedia.kind, DraftMedia.position, DraftMedia.id)
    ))


def publishable(session: Session, draft_id: int) -> list[tuple[str, Path, str]]:
    """The uploads a channel can post, video first, then photos in order. Videos over Telegram's bot limit
    are left out (the post then goes out with the photos)."""
    out = []
    for m in for_draft(session, draft_id):
        if m.kind == "video" and m.size > TELEGRAM_VIDEO_MAX:
            continue
        path = path_of(m)
        if path.is_file():
            out.append((m.kind, path, m.content_type))
    return sorted(out, key=lambda f: f[0] != "video")


def as_dict(m: DraftMedia) -> dict:
    return {"id": m.id, "kind": m.kind, "url": f"/api/media/{m.id}", "size": m.size, "name": m.original_name,
            "content_type": m.content_type}
