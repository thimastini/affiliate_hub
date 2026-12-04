"""Photos and videos the owner uploads for a draft.

Files are checked by their first bytes, not by the name or the browser's Content-Type, and stored under
a random server-chosen name, so an upload can't pick its own path or pretend to be HTML or SVG.
They live at MEDIA_DIR/<uid>/<draft id>/<file>; the draft's `media` list describes them, and serving
a file reads no documents.
"""

import os
import re
import secrets
from dataclasses import dataclass
from pathlib import Path

import httpx
from app.store import docs

from app.config import get_settings
from app.services import music
from app.store import Db, drafts
from app.store.base import encode
from app.store.records import Draft, Product
from app.timeutil import now_utc

IMAGE_MAX = 10 * 1024 * 1024  # Telegram's limit for photos sent by bots
VIDEO_MAX = 300 * 1024 * 1024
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


FILE_NAME = re.compile(r"[0-9a-f]{32}\.(jpg|png|webp|mp4|mov|webm)")
DRAFT_ID = re.compile(r"[A-Za-z0-9]{1,64}")
CONTENT_TYPES = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp", "mp4": "video/mp4",
                 "mov": "video/quicktime", "webm": "video/webm"}


def media_root(uid: str) -> Path:
    return Path(get_settings().media_dir) / uid


def file_path(uid: str, draft_id: str, name: str) -> Path | None:
    """The file's path, or None when the ids aren't shaped like ours (so no path can climb out)."""
    if not DRAFT_ID.fullmatch(draft_id) or not FILE_NAME.fullmatch(name) or not DRAFT_ID.fullmatch(uid):
        return None
    return media_root(uid) / draft_id / name


def content_type(name: str) -> str:
    return CONTENT_TYPES[name.rsplit(".", 1)[-1]]


def clean_name(name: str) -> str:
    keep = "".join(c for c in name if c.isalnum() or c in " ._-()").strip()
    return keep[:120] or "arquivo"


async def save_upload(db: Db, draft: Draft, chunks, original_name: str, source: str | None = None) -> dict:
    """Stream an upload to disk, checking type and size as it arrives, then list it on the draft."""
    folder = media_root(db.uid) / draft.id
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
        draft = drafts.get(db, draft.id) or draft  # the latest list, not the one read before the upload
        photos = [m for m in draft.media if m["kind"] == "image"]
        if kind.kind == "image" and len(photos) >= MAX_IMAGES:
            raise MediaRejected(f"No máximo {MAX_IMAGES} fotos por rascunho.")
        name = f"{secrets.token_hex(16)}.{kind.ext}"
        os.replace(tmp, folder / name)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    entry = {"file": name, "kind": kind.kind, "content_type": kind.content_type, "size": size,
             "original_name": clean_name(original_name), "created_at": now_utc(),
             "position": max((m["position"] for m in photos), default=0) + 1 if kind.kind == "image" else 0}
    if source:  # the product photo this is a copy of
        entry["source"] = source
    if kind.kind == "video":  # one video per draft: a new one replaces the old
        for old in [m for m in draft.media if m["kind"] == "video"]:
            delete(db, draft, old["file"])
    # ArrayUnion: an upload finishing at the same time isn't lost
    db.col("drafts").document(draft.id).update({"media": docs.ArrayUnion([encode(entry)])})
    return entry


async def save_bytes(db: Db, draft: Draft, data: bytes, name: str, source: str | None = None) -> dict:
    """Store bytes made or fetched on the server, checked exactly like an upload."""
    async def chunks():
        yield data

    return await save_upload(db, draft, chunks(), name, source)


def product_photos(draft: Draft, product: Product | None) -> list[str]:
    """The product's own photos (https only), the one the draft was made with first."""
    urls = [draft.image_url, product.image_url if product else None]
    return list(dict.fromkeys(u for u in urls if u and u.startswith("https://")))


def copied(draft: Draft, index: int, url: str) -> bool:
    """Whether product photo `index` is already among the draft's photos; copies made before sources were kept go by name."""
    return any(m.get("source") == url or ("source" not in m and m["original_name"] == f"produto-{index + 1}.jpg")
               for m in draft.media if m["kind"] == "image")


def fetch_photo(url: str) -> bytes:
    """Download one product photo from the store's servers; only a JPG, PNG or WebP within the size limit."""
    try:
        with httpx.stream("GET", url, timeout=20, follow_redirects=True) as r:
            r.raise_for_status()
            data = b""
            for chunk in r.iter_bytes():
                data += chunk
                if len(data) > IMAGE_MAX:
                    raise MediaRejected("A foto do produto é grande demais.")
    except httpx.HTTPError as exc:
        raise MediaRejected("Não foi possível baixar a foto do produto. Tente de novo.") from exc
    found = sniff(data[:16])
    if found is None or found.kind != "image":
        raise MediaRejected("A loja não devolveu uma foto válida para este produto.")
    return data


def delete(db: Db, draft: Draft, name: str) -> bool:
    entry = next((m for m in draft.media if m["file"] == name), None)
    if entry is None:
        return False
    path = file_path(db.uid, draft.id, name)
    if path:
        path.unlink(missing_ok=True)
    db.col("drafts").document(draft.id).update({"media": docs.ArrayRemove([encode(entry)])})
    draft.media = [m for m in draft.media if m is not entry]
    return True


def ordered(draft: Draft) -> list[dict]:
    """Photos by position, then the video."""
    return sorted(draft.media, key=lambda m: (m["kind"], m["position"], m["created_at"]))


def publishable(uid: str, draft: Draft) -> list[tuple[str, Path, str]]:
    """The owner's uploads, video first, then photos in order. Each channel applies its own limits."""
    out = []
    for m in ordered(draft):
        path = file_path(uid, draft.id, m["file"])
        if path and path.is_file():
            out.append((m["kind"], path, m["content_type"]))
    return sorted(out, key=lambda f: f[0] != "video")


def as_dict(draft_id: str, m: dict) -> dict:
    tune = m.get("music")  # only on videos the hub made (services/soundtrack.py)
    return {"id": m["file"], "kind": m["kind"], "url": f"/api/media/{draft_id}/{m['file']}", "size": m["size"],
            "name": m["original_name"], "content_type": m["content_type"],
            "music": tune and {"on": tune["on"], "volume": tune["volume"], "bpm": tune["bpm"], "mood": tune["style"],
                               "style": music.STYLES[tune["style"]].name,
                               "elaborate": tune.get("elaborate", False),
                               # For the player: the silent video, and the music it loops gap-free at its own volume.
                               "preview": f"/api/drafts/{draft_id}/music-preview/video?track={tune['seed']}",
                               "track": f"/api/drafts/{draft_id}/music-preview/music?track={tune['seed']}"}}
