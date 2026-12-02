from decimal import Decimal

from fastapi import APIRouter, Depends

from app.auth import current_db
from app.services import bio
from app.store import Db, posts

router = APIRouter()


@router.get("/posts")
def list_posts(limit: int = 50, offset: int = 0, include_fixture: bool = False, db: Db = Depends(current_db)):
    clicks = bio.clicks(db)
    found = posts.recent(db, None, min(limit, 200) + max(offset, 0))[max(offset, 0):]
    return [
        {
            "id": p.number,
            "channel": p.channel,
            "external_post_id": p.external_post_id,
            "sub_id": p.sub_id,
            "link": p.link,
            "published_at": p.published_at,
            "product_id": p.product_id,
            "product_title": p.title,
            # cards clicked on the public link page; None for posts that never appear there
            "page_clicks": clicks.get(p.number, 0) if bio.page_for(p.channel) else None,
            # kept on the post by the conversions import
            "commission": p.commission if include_fixture or p.program != "fixture" else Decimal(0),
        }
        for p in found
    ]
