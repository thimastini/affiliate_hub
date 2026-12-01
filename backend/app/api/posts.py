from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import Conversion, Draft, Post, Product, Program
from app.services.earnings import CANCELLED

router = APIRouter()


@router.get("/posts")
def list_posts(
    limit: int = 50, offset: int = 0, include_fixture: bool = False, session: Session = Depends(get_session)
):
    fixture_id = session.scalar(select(Program.id).where(Program.name == "fixture"))
    rows = session.execute(
        select(Post, Product.title, Product.id)
        .join(Draft, Draft.id == Post.draft_id)
        .join(Product, Product.id == Draft.product_id)
        .order_by(Post.published_at.desc())
        .limit(min(limit, 200))
        .offset(offset)
    ).all()
    out = []
    for post, title, product_id in rows:
        commission = session.scalar(
            select(func.coalesce(func.sum(Conversion.commission), 0)).where(
                Conversion.sub_id == post.sub_id,
                Conversion.status.not_in(CANCELLED),
                *([] if include_fixture else [Conversion.program_id != fixture_id]),
            )
        )
        out.append(
            {
                "id": post.id,
                "channel": post.channel,
                "external_post_id": post.external_post_id,
                "sub_id": post.sub_id,
                "link": post.link,
                "published_at": post.published_at,
                "product_id": product_id,
                "product_title": title,
                "commission": Decimal(commission),
            }
        )
    return out
