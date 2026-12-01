from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors.base import Connector
from app.models import Niche, Offer, Product, Program
from app.services.scoring import PINNED_BOOST, score
from app.timeutil import now_utc


def ingest_offers(session: Session, connector: Connector, max_pages: int = 3) -> int:
    program = session.scalar(select(Program).where(Program.name == connector.program))
    upserted = 0
    failed: list[tuple[str, Exception]] = []
    niches = session.scalars(select(Niche).where(Niche.enabled)).all()
    total = sum(len(n.keywords) for n in niches)
    for niche in niches:
        for keyword in niche.keywords:
            try:
                upserted += _ingest_keyword(session, connector, program, niche, keyword, max_pages)
            except Exception as exc:  # one bad keyword (e.g. rate limit) must not stop the rest
                session.rollback()
                failed.append((keyword, exc))
    if failed:
        names = ", ".join(k for k, _ in failed)
        raise RuntimeError(f"{len(failed)} of {total} keywords failed: {names} (first error: {failed[0][1]})")
    return upserted


def _ingest_keyword(
    session: Session, connector: Connector, program: Program, niche: Niche, keyword: str, max_pages: int
) -> int:
    upserted = 0
    for page in range(1, max_pages + 1):
        offers, has_next = connector.fetch_offers(keyword, page)
        for o in offers:
            product = session.scalar(
                select(Product).where(
                    Product.program_id == program.id, Product.external_id == o.external_id
                )
            )
            if product is None:
                product = Product(program_id=program.id, external_id=o.external_id, niche_id=niche.id)
                session.add(product)
            product.title, product.url, product.image_url = o.title, o.url, o.image_url
            product.price, product.rating, product.sales = o.price, o.rating, o.sales
            product.shop_name = o.shop_name
            product.updated_at = now_utc()
            session.flush()
            session.add(
                Offer(
                    product_id=product.id,
                    commission_rate=o.commission_rate,
                    extra_commission_rate=o.extra_commission_rate,
                )
            )
            upserted += 1
        if not has_next:
            break
    session.commit()  # per keyword: a later failure keeps what was already fetched
    return upserted


def latest_offer(session: Session, product_id: int) -> Offer | None:
    return session.scalar(
        select(Offer).where(Offer.product_id == product_id).order_by(Offer.seen_at.desc(), Offer.id.desc())
    )


def score_products(session: Session) -> None:
    for product in session.scalars(select(Product)).all():
        offer = latest_offer(session, product.id)
        if product.excluded or offer is None or not product.price or product.price <= 0:
            product.score = None
            continue
        s = score(
            product.price,
            product.rating or 0.0,
            product.sales or 0,
            offer.commission_rate + offer.extra_commission_rate,
        )
        product.score = s + PINNED_BOOST if product.pinned else s
    session.commit()
