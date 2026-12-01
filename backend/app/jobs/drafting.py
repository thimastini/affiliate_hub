from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Draft, Niche, Product, Program
from app.services.copywriter import write_copy
from app.timeutil import now_utc

CHANNEL = "telegram"
REPOST_AFTER = timedelta(days=14)


def build_drafts(session: Session, per_niche: int = 5, program: str | None = None, llm=None) -> int:
    """Create drafts for the best unposted products, then write their copy (one model chain per draft)."""
    recent = (
        select(Draft.product_id)
        .where(
            Draft.status.in_(["pending", "approved", "published"]),
            Draft.created_at >= now_utc() - REPOST_AFTER,
        )
        .scalar_subquery()
    )
    program_id = (
        session.scalar(select(Program.id).where(Program.name == program)) if program else None
    )
    created = 0
    new: list[Draft] = []
    for niche in session.scalars(select(Niche).where(Niche.enabled)).all():
        products = session.scalars(
            select(Product)
            .where(
                Product.niche_id == niche.id,
                Product.score.is_not(None),
                Product.excluded.is_(False),
                Product.id.not_in(recent),
                *([Product.program_id == program_id] if program else []),
            )
            .order_by(Product.score.desc())
            .limit(per_niche)
        ).all()
        for p in products:
            draft = Draft(product_id=p.id, channel=CHANNEL, text=p.title, image_url=p.image_url)
            session.add(draft)
            new.append(draft)
            created += 1
    session.commit()  # drafts exist before any slow model call
    for draft in new:
        write_copy(session, draft, llm)
        session.commit()
    return created
