"""The music on a draft's generated video: made with the video, then regenerated, turned off or set louder or softer.

Next to the published video, the draft's folder keeps the silent video and the music, so a change only mixes
them again. Each mix is stored as a new file (stored files never change: browsers cache them for good).
"""

import logging
import secrets
from pathlib import Path

from fastapi.concurrency import run_in_threadpool

from app.services import media, music
from app.store import Db, catalog, categories, drafts
from app.store.base import encode
from app.store.records import Draft

log = logging.getLogger(__name__)
VIDEO, MUSIC = "soundtrack-video.mp4", "soundtrack-music.wav"  # not shaped like media file names: never served
DEFAULT_VOLUME = 30  # percent of the platforms' usual loudness: under any voice-over, room to go up


def category_style(db: Db, draft: Draft) -> str:
    product = catalog.get_product(db, draft.product_id)
    category = categories.get(db, product.category_id) if product else None
    if category and category.mood in music.STYLES:
        return category.mood
    return music.style_for(categories.name(db.client, product.category_id) if product else None)


def _render(folder: Path, meta: dict) -> dict:
    """New music for the video, from a new random seed."""
    seed = secrets.randbits(32)
    bpm = music.render(meta["seconds"], meta["style"], seed, folder / MUSIC, meta.get("elaborate", False))
    return {**meta, "seed": seed, "bpm": round(bpm, 1), "on": True}


def compose(folder: Path, video: Path, seconds: float, style: str) -> dict:
    """Keep the freshly made silent video and give it music (the simple arrangement); returns the music settings."""
    video.replace(folder / VIDEO)
    return _render(folder, {"style": style, "seconds": seconds, "volume": DEFAULT_VOLUME})


async def regenerate(folder: Path, meta: dict) -> dict:
    return await run_in_threadpool(_render, folder, meta)


async def store(db: Db, draft: Draft, folder: Path, meta: dict, name: str = "video-das-fotos.mp4") -> None:
    """Mix the video as the settings say and make it the draft's video, replacing the previous mix."""
    out = folder / f".mix-{secrets.token_hex(8)}.mp4"
    try:
        await run_in_threadpool(music.mix, folder / VIDEO, folder / MUSIC if meta["on"] else None, meta["volume"], out)
        entry = await media.save_bytes(db, draft, out.read_bytes(), name)
    finally:
        out.unlink(missing_ok=True)
    fresh = drafts.get(db, draft.id) or draft
    for m in fresh.media:
        if m["file"] == entry["file"]:
            m["music"] = meta
    db.col("drafts").document(draft.id).update({"media": [encode(m) for m in fresh.media]})


def discard(folder: Path) -> None:
    # soundtrack-preview-*: full-volume copies the player used before it looped the music itself
    for path in (folder / VIDEO, folder / MUSIC, *folder.glob("soundtrack-preview-*.mp4")):
        path.unlink(missing_ok=True)

