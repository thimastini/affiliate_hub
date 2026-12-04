from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.auth import current_db
from app.services import bio
from app.jobs.ingest import product_score
from app.store import Db, catalog, drafts, posts
from app.store.records import Product

router = APIRouter()


def product_dict(p: Product) -> dict:
    return {
        "id": p.id,
        "program": p.program,
        "external_id": p.external_id,
        "title": p.title,
        "url": p.url,
        "image_url": p.image_url,
        "price": p.price,
        "rating": p.rating,
        "sales": p.sales,
        "shop_name": p.shop_name,
        "category_id": p.category_id,
        "subcategory_id": p.subcategory_id,
        "discount_rate": p.discount_rate,
        "shop_type": p.shop_type,
        "period_end": p.period_end,
        "pinned": p.pinned,
        "excluded": p.excluded,
        "score": p.score,
        "commission_rate": p.commission_rate,
        "extra_commission_rate": p.extra_commission_rate,
        "updated_at": p.updated_at,
    }


@router.get("/products")
def list_products(category_id: str | None = None, q: str | None = None, sort: str = "score", limit: int = 50,
                  db: Db = Depends(current_db)):
    total, items = catalog.list_products(db, category_id=category_id, q=q, sort=sort, limit=min(limit, 200))
    waiting, published = drafts.waiting_drafts(db), posts.last_published(db)
    return {"total": total, "items": [{**product_dict(p), "has_draft": p.id in waiting, "draft": waiting.get(p.id),
                                       "published_at": published.get(p.id)} for p in items]}


class ProductPatch(BaseModel):
    pinned: bool | None = None
    excluded: bool | None = None


@router.patch("/products/{product_id}")
def patch_product(product_id: str, body: ProductPatch, db: Db = Depends(current_db)):
    p = catalog.get_product(db, product_id)
    if p is None:
        raise HTTPException(404, "product not found")
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(p, field, value)
    p.score = product_score(p)  # pinning lifts it to the top; excluding takes it out of drafting
    catalog.save_product(db, p)
    if body.excluded:
        bio.refresh_prices(db, {p.id: p})  # and off the link-in-bio page
        bio.refresh(db)
    return product_dict(p)
