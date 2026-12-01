from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors.base import Connector
from app.jobs.ingest import latest_offer
from app.models import Draft, Post, Product, Program
from app.publishers.base import Publisher
from app.services.drafts import expire_stale_drafts, render_message


def publish_due(
    session: Session, connector: Connector, publishers: dict[str, Publisher], now: datetime
) -> int:
    """Publish at most one due, approved draft per channel."""
    expire_stale_drafts(session, now)
    program_id = session.scalar(select(Program.id).where(Program.name == connector.program))
    published = 0
    for channel, publisher in publishers.items():
        draft = session.scalar(
            select(Draft)
            .join(Product, Product.id == Draft.product_id)
            .where(
                Draft.channel == channel,
                Draft.status == "approved",
                Draft.scheduled_for <= now,
                # Only products of the active program can get a link from this connector.
                Product.program_id == program_id,
            )
            .order_by(Draft.scheduled_for, Draft.id)
        )
        if draft is None:
            continue
        product = session.get(Product, draft.product_id)
        offer = latest_offer(session, product.id)
        try:
            post = Post(draft_id=draft.id, channel=channel)
            session.add(post)
            session.flush()
            sub_ids = [publisher.channel_code, str(post.id)]
            post.sub_id = "-".join(sub_ids)
            post.link = connector.make_link(product.url, sub_ids)
            text = render_message(draft.text, product.price, offer.seen_at, post.link)
            post.external_post_id = publisher.publish(text, draft.image_url)
            post.published_at = now
            draft.status = "published"
            session.commit()
            published += 1
        except Exception:
            session.rollback()
            raise
    return published
