from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_session
from app.jobs.ingest import latest_offer
from app.models import Product, Program

router = APIRouter()


def product_dict(session: Session, p: Product) -> dict:
    offer = latest_offer(session, p.id)
    return {
        "id": p.id,
        "program": session.get(Program, p.program_id).name,
        "external_id": p.external_id,
        "title": p.title,
        "url": p.url,
        "image_url": p.image_url,
        "price": p.price,
        "rating": p.rating,
        "sales": p.sales,
        "shop_name": p.shop_name,
        "niche_id": p.niche_id,
        "pinned": p.pinned,
        "excluded": p.excluded,
        "score": p.score,
        "commission_rate": offer.commission_rate if offer else None,
        "extra_commission_rate": offer.extra_commission_rate if offer else None,
        "updated_at": p.updated_at,
    }


@router.get("/products")
def list_products(
    niche_id: int | None = None,
    q: str | None = None,
    sort: str = "score",
    limit: int = 50,
    offset: int = 0,
    session: Session = Depends(get_session),
):
    stmt = select(Product)
    if niche_id is not None:
        stmt = stmt.where(Product.niche_id == niche_id)
    if q:
        stmt = stmt.where(Product.title.ilike(f"%{q}%"))
    order = {
        "score": Product.score.desc().nulls_last(),
        "price": Product.price.asc(),
        "sales": Product.sales.desc(),
        "updated": Product.updated_at.desc(),
    }.get(sort, Product.score.desc().nulls_last())
    total = session.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = session.scalars(stmt.order_by(order, Product.id).limit(min(limit, 200)).offset(offset)).all()
    return {"total": total, "items": [product_dict(session, p) for p in rows]}


class ProductPatch(BaseModel):
    pinned: bool | None = None
    excluded: bool | None = None


@router.patch("/products/{product_id}")
def patch_product(product_id: int, body: ProductPatch, session: Session = Depends(get_session)):
    p = session.get(Product, product_id)
    if p is None:
        raise HTTPException(404, "product not found")
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(p, field, value)
    session.commit()
    return product_dict(session, p)
