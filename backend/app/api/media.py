from urllib.parse import quote, unquote

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import Draft, DraftMedia
from app.services import media

router = APIRouter()
EDITABLE = ("pending", "approved", "failed")


def _editable_draft(session: Session, draft_id: int) -> Draft:
    d = session.get(Draft, draft_id)
    if d is None:
        raise HTTPException(404, "draft not found")
    if d.status not in EDITABLE:
        raise HTTPException(409, f"draft is {d.status}")
    return d


@router.post("/drafts/{draft_id}/media", status_code=201)
async def upload(draft_id: int, request: Request, session: Session = Depends(get_session)):
    """The raw file is the request body; its name comes in X-Filename (URL-encoded)."""
    _editable_draft(session, draft_id)
    name = unquote(request.headers.get("x-filename", "arquivo"))
    try:
        m = await media.save_upload(session, draft_id, request.stream(), name)
    except media.MediaRejected as exc:
        raise HTTPException(422, str(exc)) from exc
    return media.as_dict(m)


@router.get("/media/{media_id}")
def serve(media_id: int, session: Session = Depends(get_session)):
    m = session.get(DraftMedia, media_id)
    if m is None:
        raise HTTPException(404, "media not found")
    path = media.path_of(m)
    if not path.is_file():
        raise HTTPException(404, "file missing")
    return FileResponse(  # supports Range requests, so videos can seek
        path,
        media_type=m.content_type,
        headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{quote(m.original_name)}",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; sandbox",
            "Cache-Control": "private, max-age=31536000, immutable",  # a stored file never changes
        },
    )


@router.delete("/media/{media_id}", status_code=204)
def remove(media_id: int, session: Session = Depends(get_session)):
    m = session.get(DraftMedia, media_id)
    if m is None:
        raise HTTPException(404, "media not found")
    _editable_draft(session, m.draft_id)
    media.delete(session, m)


class Order(BaseModel):
    ids: list[int]


@router.put("/drafts/{draft_id}/media/order")
def reorder(draft_id: int, body: Order, session: Session = Depends(get_session)):
    """Photo order; the first is the cover (the one Telegram posts)."""
    _editable_draft(session, draft_id)
    photos = {m.id: m for m in media.for_draft(session, draft_id) if m.kind == "image"}
    if sorted(body.ids) != sorted(photos):
        raise HTTPException(422, "send every photo id of this draft, once")
    for i, mid in enumerate(body.ids):
        photos[mid].position = i
    session.commit()
    return [media.as_dict(m) for m in media.for_draft(session, draft_id)]
