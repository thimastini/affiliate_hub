from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.connectors.base import Connector
from app.jobs.ingest import latest_offer
from app.models import Draft, Post, Product, Program
from app.publishers.base import Publisher
from app.services import compose, media
from app.services.drafts import expire_stale_drafts, posting_window
from app.services.links import MANUAL
from app.timeutil import as_utc, to_sp

# How late a run may still publish the closing-hour slot (cron runs every 5 min; covers a restart too).
LAST_SLOT_GRACE = timedelta(minutes=15)


def publish_due(
    session: Session, connector: Connector, publishers: dict[str, Publisher], now: datetime
) -> int:
    """Publish at most one due, approved draft per channel.

    A draft whose publish fails becomes "failed" so it can't block the rest of the queue;
    the owner can approve it again from the dashboard.
    """
    expire_stale_drafts(session, now)
    window = posting_window(session)
    local = to_sp(now)
    opens = local.replace(hour=window["start_hour"], minute=0, second=0, microsecond=0)
    closes = local.replace(hour=window["end_hour"], minute=0, second=0, microsecond=0)
    # The last slot is at the closing hour itself (next_free_slot includes it), and runs land a few
    # seconds or minutes after a slot. Give that slot a grace period instead of an exact-instant match.
    if not opens <= local <= closes + LAST_SLOT_GRACE:
        return 0  # overdue drafts wait for the window instead of going out at night
    spacing = timedelta(minutes=window["interval_minutes"])
    program_id = session.scalar(select(Program.id).where(Program.name == connector.program))
    published = 0
    for channel, publisher in publishers.items():
        last = session.scalar(
            select(func.max(Post.published_at)).where(
                Post.channel == channel,
                func.coalesce(Post.external_post_id, "") != MANUAL,  # posts copied by hand don't use the bot's slots
            )
        )
        if last is not None and now - as_utc(last) < spacing:
            continue  # after downtime, keep the slot spacing instead of draining the backlog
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
        post = Post(draft_id=draft.id, channel=channel)
        session.add(post)
        session.commit()  # get the post id, and release SQLite's write lock before network calls
        try:
            sub_ids = [publisher.channel_code, str(post.id)]
            # A link the owner typed wins; it isn't tracked by our sub-ID.
            link = draft.link_override or connector.make_link(product.url, sub_ids)
            text = compose.telegram_html(draft, product, offer, link)
            files = media.publishable(session, draft.id)
            external_id = (
                publisher.publish(text, draft.image_url, files=files) if files else publisher.publish(text, draft.image_url)
            )
        except Exception:
            session.rollback()
            session.delete(post)
            draft.status = "failed"
            session.commit()
            raise
        post.sub_id, post.link = "-".join(sub_ids), link
        post.external_post_id, post.published_at = external_id, now
        draft.status = "published"
        session.commit()
        published += 1
    return published
