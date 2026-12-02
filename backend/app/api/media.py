from urllib.parse import unquote

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.auth import current_db
from app.services import media
from app.store import Db, drafts
from app.store.base import encode
from app.store.records import Draft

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
    if not media.delete(db, d, name):
        raise HTTPException(404, "media not found")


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
