"""The music on a draft's generated video: made with the video, then regenerated, turned off or set louder or softer.

Next to the published video, the draft's folder keeps the silent video and the music, so a change only mixes
them again. Each mix is stored as a new file (stored files never change: browsers cache them for good).
"""

import logging
import secrets
from pathlib import Path

from fastapi.concurrency import run_in_threadpool

from app.services import media, music
from app.store import Db, catalog, drafts
from app.store.base import encode
from app.store.records import Draft

log = logging.getLogger(__name__)
VIDEO, MUSIC = "soundtrack-video.mp4", "soundtrack-music.wav"  # not shaped like media file names: never served
DEFAULT_VOLUME = 30  # percent of the platforms' usual loudness: under any voice-over, room to go up


def niche_style(db: Db, draft: Draft) -> str:
    product = catalog.get_product(db, draft.product_id)
    niche = catalog.get_niche(db, product.niche_id) if product and product.niche_id else None
    if niche and niche.mood in music.STYLES:
        return niche.mood
    return music.style_for(niche.name if niche else None)


def _render(folder: Path, meta: dict) -> dict:
    """New music for the video, from a new random seed."""
    seed = secrets.randbits(32)
    bpm = music.render(meta["seconds"], meta["style"], seed, folder / MUSIC)
    return {**meta, "seed": seed, "bpm": round(bpm, 1), "on": True}


def compose(folder: Path, video: Path, seconds: float, style: str) -> dict:
    """Keep the freshly made silent video and give it music; returns the music settings."""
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


def preview(folder: Path, meta: dict) -> Path:
    """The video with its music at full volume, for the player, which turns it down to the chosen level itself:
    moving the volume never reloads the video. One file per track (named by its seed), made on first play."""
    path = folder / f"soundtrack-preview-{meta['seed']}.mp4"
    if not path.is_file():
        for old in folder.glob("soundtrack-preview-*.mp4"):
            old.unlink(missing_ok=True)
        part = folder / f".preview-{secrets.token_hex(8)}.mp4"
        try:
            music.mix(folder / VIDEO, folder / MUSIC, 100, part)
            part.replace(path)  # whole or not at all, even if two requests race
        finally:
            part.unlink(missing_ok=True)
    return path


def discard(folder: Path) -> None:
    for path in (folder / VIDEO, folder / MUSIC, *folder.glob("soundtrack-preview-*.mp4")):
        path.unlink(missing_ok=True)

