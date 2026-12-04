import logging
import secrets
from typing import Literal
from urllib.parse import unquote

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator

from app.auth import current_db
from app.services import media, music, slideshow, soundtrack
from app.store import Db, catalog, drafts
from app.store.base import encode
from app.store.records import Draft

log = logging.getLogger(__name__)
router = APIRouter()
EDITABLE = ("pending", "approved", "failed")


def _editable_draft(db: Db, draft_id: str) -> Draft:
    d = drafts.get(db, draft_id)
    if d is None:
        raise HTTPException(404, "draft not found")
    if d.status not in EDITABLE:
        raise HTTPException(409, f"draft is {d.status}")
    return d


@router.post("/drafts/{draft_id}/media", status_code=201)
async def upload(draft_id: str, request: Request, db: Db = Depends(current_db)):
    """The raw file is the request body; its name comes in X-Filename (URL-encoded)."""
    d = _editable_draft(db, draft_id)
    name = unquote(request.headers.get("x-filename", "arquivo"))
    try:
        m = await media.save_upload(db, d, request.stream(), name)
    except media.MediaRejected as exc:
        raise HTTPException(422, str(exc)) from exc
    return media.as_dict(draft_id, m)


@router.get("/media/{draft_id}/{name}")
def serve(draft_id: str, name: str, db: Db = Depends(current_db)):
    """Straight from the person's own folder: no document is read."""
    path = media.file_path(db.uid, draft_id, name)
    if path is None or not path.is_file():
        raise HTTPException(404, "media not found")
    return FileResponse(  # supports Range requests, so videos can seek
        path,
        media_type=media.content_type(name),
        headers={
            "Content-Disposition": "inline",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; sandbox",
            "Cache-Control": "private, max-age=31536000, immutable",  # a stored file never changes
        },
    )


@router.delete("/media/{draft_id}/{name}", status_code=204)
def remove(draft_id: str, name: str, db: Db = Depends(current_db)):
    d = _editable_draft(db, draft_id)
    had_music = any(m["file"] == name and m.get("music") for m in d.media)
    if not media.delete(db, d, name):
        raise HTTPException(404, "media not found")
    if had_music:
        soundtrack.discard(media.media_root(db.uid) / d.id)


class Order(BaseModel):
    ids: list[str]


@router.put("/drafts/{draft_id}/media/order")
def reorder(draft_id: str, body: Order, db: Db = Depends(current_db)):
    """Photo order; the first is the cover (the one Telegram posts)."""
    d = _editable_draft(db, draft_id)
    photos = {m["file"]: m for m in d.media if m["kind"] == "image"}
    if sorted(body.ids) != sorted(photos):
        raise HTTPException(422, "send every photo id of this draft, once")
    for i, name in enumerate(body.ids):
        photos[name]["position"] = i
    db.col("drafts").document(d.id).update({"media": [encode(m) for m in d.media]})
    return [media.as_dict(d.id, m) for m in media.ordered(d)]


class FromProduct(BaseModel):
    photos: list[int] = Field(default=[], max_length=media.MAX_IMAGES)  # product photos to add, by position
    # The video's photos in order: "product:<position>" or the id of a photo already on the draft.
    video: list[str] = Field(default=[], max_length=slideshow.MAX_PHOTOS)


@router.post("/drafts/{draft_id}/media/from-product")
async def from_product(draft_id: str, body: FromProduct, db: Db = Depends(current_db)):
    """Copy chosen product photos into the draft and/or make its video from chosen photos.

    Photos are picked by position in the server's own list, so the browser never names a URL to fetch.
    """
    d = _editable_draft(db, draft_id)
    offered = media.product_photos(d, catalog.get_products(db, [d.product_id]).get(d.product_id))
    uploaded = {m["file"] for m in d.media if m["kind"] == "image"}
    picks: list[int | str] = []
    for source in body.video:
        index = source.removeprefix("product:")
        if source.startswith("product:") and index.isdigit() and int(index) < len(offered):
            picks.append(int(index))
        elif source in uploaded:
            picks.append(source)
        else:
            raise HTTPException(422, "Foto do vídeo não encontrada. Abra o rascunho de novo.")
    if not body.photos and not picks:
        raise HTTPException(422, "Escolha ao menos uma foto.")
    if any(not 0 <= i < len(offered) for i in body.photos):
        raise HTTPException(422, "Foto do produto não encontrada. Abra o rascunho de novo.")
    folder = media.media_root(db.uid) / d.id
    temps = []
    try:
        fetched = {i: await run_in_threadpool(media.fetch_photo, offered[i])
                   for i in dict.fromkeys([*body.photos, *(p for p in picks if isinstance(p, int))])}
        for i in dict.fromkeys(body.photos):
            await media.save_bytes(db, d, fetched[i], f"produto-{i + 1}.jpg", offered[i])
        if picks:
            folder.mkdir(parents=True, exist_ok=True)
            inputs = []
            for p in picks:
                if isinstance(p, int):
                    temps.append(folder / f".product-{secrets.token_hex(8)}")
                    temps[-1].write_bytes(fetched[p])
                    inputs.append(temps[-1])
                else:
                    inputs.append(media.file_path(db.uid, d.id, p))
            temps.append(folder / f".video-{secrets.token_hex(8)}.mp4")
            seconds = await run_in_threadpool(slideshow.render, inputs, temps[-1])
            try:
                meta = await run_in_threadpool(soundtrack.compose, folder, temps[-1], seconds, soundtrack.category_style(db, d))
                await soundtrack.store(db, d, folder, meta)
            except music.MusicError:  # the video still goes out, with its silent track
                log.exception("music for draft %s failed", d.id)
                video = folder / soundtrack.VIDEO if (folder / soundtrack.VIDEO).is_file() else temps[-1]
                await media.save_bytes(db, d, video.read_bytes(), "video-das-fotos.mp4")
                soundtrack.discard(folder)
    except media.MediaRejected as exc:
        raise HTTPException(422, str(exc)) from exc
    except slideshow.SlideshowError as exc:
        raise HTTPException(503, str(exc)) from exc
    finally:
        for t in temps:
            t.unlink(missing_ok=True)
    return [media.as_dict(d.id, m) for m in media.ordered(drafts.get(db, d.id))]


class MusicChange(BaseModel):
    on: bool | None = None  # off: the video goes out silent
    volume: int | None = Field(default=None, ge=0, le=100)  # percent
    regenerate: bool = False  # new music from a new random seed
    mood: str | None = None  # new music in this style, whatever the category
    elaborate: bool | None = None  # new music in the "Elaborada" (True) or "Simples" (False) arrangement

    @field_validator("mood")
    @classmethod
    def known_mood(cls, v: str | None) -> str | None:
        if v is not None and v not in music.STYLES:
            raise ValueError("unknown mood")
        return v


@router.patch("/drafts/{draft_id}/media/{name}/music")
async def change_music(draft_id: str, name: str, body: MusicChange, db: Db = Depends(current_db)):
    """Regenerate, turn off or set the volume of the music on a video the hub made; the video is mixed again."""
    d = _editable_draft(db, draft_id)
    entry = next((m for m in d.media if m["file"] == name and m.get("music")), None)
    folder = media.media_root(db.uid) / d.id
    if entry is None or not (folder / soundtrack.VIDEO).is_file():
        raise HTTPException(404, "Este vídeo não tem música do hub. Crie o vídeo de novo a partir das fotos.")
    meta = dict(entry["music"])
    if body.volume is not None:
        meta["volume"] = body.volume
    if body.on is not None:
        meta["on"] = body.on
    try:
        if body.mood:
            meta["style"] = body.mood
        if body.elaborate is not None:
            meta["elaborate"] = body.elaborate
        if body.regenerate or body.mood or body.elaborate is not None:
            meta = await soundtrack.regenerate(folder, meta)
        await soundtrack.store(db, d, folder, meta, entry["original_name"])
    except music.MusicError as exc:
        log.exception("music change for draft %s failed", d.id)
        raise HTTPException(503, "Não foi possível criar a música. Tente de novo.") from exc
    return [media.as_dict(d.id, m) for m in media.ordered(drafts.get(db, d.id))]


@router.get("/drafts/{draft_id}/music-preview/{part}")
def music_preview(draft_id: str, part: Literal["video", "music"], db: Db = Depends(current_db)):
    """For the player: the silent video, or the music it loops gap-free on its own (a looping video's own sound
    stops for a moment at every restart). `?track=` only names the track, so each one caches apart."""
    d = drafts.get(db, draft_id)
    entry = next((m for m in d.media if m.get("music")), None) if d else None
    path = media.media_root(db.uid) / d.id / (soundtrack.VIDEO if part == "video" else soundtrack.MUSIC) if d else None
    if entry is None or not path.is_file():
        raise HTTPException(404, "media not found")
    return FileResponse(path, media_type="video/mp4" if part == "video" else "audio/wav", headers={
        "Content-Disposition": "inline", "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "default-src 'none'; sandbox",
        "Cache-Control": "private, max-age=31536000, immutable",  # each track has its own URL
    })
