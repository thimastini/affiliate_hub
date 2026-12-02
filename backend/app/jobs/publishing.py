from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.connectors.base import Connector
from app.jobs.ingest import latest_offer
from app.models import Draft, Post, Product, Program
from app.publishers.base import Publisher, SkipChannel
from app.services import compose, media
from app.services.drafts import expire_stale_drafts, posting_window
from app.services.links import MANUAL
from app.timeutil import as_utc, to_sp

# How late a run may still publish the closing-hour slot (cron runs every 5 min; covers a restart too).
LAST_SLOT_GRACE = timedelta(minutes=15)


def publish_due(
    session: Session, connector: Connector, publishers: dict[str, Publisher], now: datetime
) -> int:
    """Publish the next due, approved draft to every automatic channel (Telegram, Pinterest...).

    Each channel gets its own post and tracked link. If a channel fails, the draft becomes "failed" so it
    can't block the queue; approving it again retries only the channels it hasn't reached yet.
    Returns the number of drafts published (0 or 1 per run, one slot per run).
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
    automatic = func.coalesce(Post.external_post_id, "") != MANUAL  # posts copied by hand don't use the bot's slots
    last = session.scalar(select(func.max(Post.published_at)).where(automatic))
    if last is not None and now - as_utc(last) < timedelta(minutes=window["interval_minutes"]):
        return 0  # after downtime, keep the slot spacing instead of draining the backlog
    program_id = session.scalar(select(Program.id).where(Program.name == connector.program))
    draft = session.scalar(
        select(Draft)
        .join(Product, Product.id == Draft.product_id)
        .where(
            Draft.status == "approved",
            Draft.scheduled_for <= now,
            # Only products of the active program can get a link from this connector.
            Product.program_id == program_id,
        )
        .order_by(Draft.scheduled_for, Draft.id)
    )
    if draft is None:
        return 0
    product = session.get(Product, draft.product_id)
    offer = latest_offer(session, product.id)
    files = media.publishable(session, draft.id)
    errors = []
    for channel, publisher in publishers.items():
        if session.scalar(select(Post.id).where(Post.draft_id == draft.id, Post.channel == channel, automatic)):
            continue  # already out on this channel (a retry after another channel failed)
        post = Post(draft_id=draft.id, channel=channel)
        session.add(post)
        session.commit()  # get the post id, and release SQLite's write lock before network calls
        try:
            sub_ids = [publisher.channel_code, str(post.id)]
            # A link the owner typed wins; it isn't tracked by our sub-ID.
            link = draft.link_override or connector.make_link(product.url, sub_ids)
            text, extra = compose.for_channel(channel, draft, product, offer, link)
            kwargs = {**extra, **({"files": files} if files else {})}
            external_id = publisher.publish(text, draft.image_url, **kwargs)
        except SkipChannel:
            session.rollback()
            session.delete(post)  # nothing this channel can post for this draft; not a failure
            session.commit()
            continue
        except Exception as exc:
            session.rollback()
            session.delete(post)
            session.commit()
            errors.append(f"{channel}: {exc}")
            continue
        post.sub_id, post.link = "-".join(sub_ids), link
        post.external_post_id, post.published_at = external_id, now
        session.commit()
    if errors:
        draft.status = "failed"
        session.commit()
        raise RuntimeError("; ".join(errors))
    draft.status = "published"
    session.commit()
    return 1
