from datetime import datetime, timedelta

from app.connectors.base import Connector
from app.publishers.base import Publisher, SkipChannel
from app.services import bio, compose, formats, media, soundtrack
from app.services.drafts import PRICE_MAX_AGE, posting_window
from app.services.links import MANUAL, new_post
from app.store import Db, catalog, drafts, posts
from app.store.users import update_user, user
from app.timeutil import as_utc, to_sp

# How late a run may still publish the closing-hour slot (cron runs every 5 min; covers a restart too).
LAST_SLOT_GRACE = timedelta(minutes=15)


def slot_open(db: Db, now: datetime) -> bool:
    """Inside the posting window, and the last automatic post is at least one interval ago."""
    window = posting_window(db)
    local = to_sp(now)
    opens = local.replace(hour=window["start_hour"], minute=0, second=0, microsecond=0)
    closes = local.replace(hour=window["end_hour"], minute=0, second=0, microsecond=0)
    # The last slot is at the closing hour itself (next_free_slot includes it), and runs land a few
    # seconds or minutes after a slot. Give that slot a grace period instead of an exact-instant match.
    if not opens <= local <= closes + LAST_SLOT_GRACE:
        return False  # overdue drafts wait for the window instead of going out at night
    last = user(db).get("last_auto_post_at")  # posts copied by hand don't use the bot's slots
    # After downtime, keep the slot spacing instead of draining the backlog.
    return last is None or now - as_utc(last) >= timedelta(minutes=window["interval_minutes"])


def publish_due(db: Db, connector: Connector, publishers: dict[str, Publisher], now: datetime) -> int:
    """Publish the next due, approved draft to every automatic channel (Telegram, Pinterest...).

    Each channel gets its own post and tracked link. If a channel fails, the draft becomes "failed" so it
    can't block the queue; approving it again retries only the channels it hasn't reached yet.
    Returns how many posts went out (one draft per run), so the caller knows to rebuild the link page.
    """
    if not slot_open(db, now):
        return 0
    draft = product = None
    for d in drafts.due(db, now):
        # Only products of the active program can get a link from this connector (ids are "<program>_<id>").
        if not d.product_id.startswith(f"{connector.program}_"):
            continue
        product = catalog.get_product(db, d.product_id)
        if product is None or product.seen_at < now - PRICE_MAX_AGE:
            d.status = "expired"  # never goes out with an older price
            drafts.update(db, d, "status")
            continue
        draft = d
        break
    if draft is None:
        return 0
    files = media.publishable(db.uid, draft)
    errors, sent = [], 0
    for channel, publisher in publishers.items():
        if any(p.external_post_id != MANUAL for p in posts.for_draft(db, draft.id, channel)):
            continue  # already out on this channel (a retry after another channel failed)
        chosen = formats.pick(files, draft.image_url, formats.allowed(db, channel))
        if chosen is None:
            continue  # nothing in a format this person allows on this channel; not a failure
        _, channel_files, image_url = chosen
        post = new_post(db, draft, product, channel, now)  # numbered before any network call
        try:
            sub_ids = [publisher.channel_code, str(post.number)]
            # A link the owner typed wins; it isn't tracked by our sub-ID.
            link = draft.link_override or connector.make_link(product.url, sub_ids)
            text, extra = compose.for_channel(channel, draft, product, link)
            kwargs = {**extra, **({"files": channel_files} if channel_files else {})}
            external_id = publisher.publish(text, image_url, **kwargs)
        except SkipChannel:
            posts.delete(db, post.number)  # nothing this channel can post for this draft; not a failure
            continue
        except Exception as exc:
            posts.delete(db, post.number)
            errors.append(f"{channel}: {exc}")
            continue
        post.sub_id, post.link, post.external_post_id = "-".join(sub_ids), link, external_id
        posts.update(db, post)
        bio.add_post(db, post, draft)
        sent += 1
    if sent:
        update_user(db, {"last_auto_post_at": now})
        draft.last_published_at = now
    draft.status = "failed" if errors else "published"
    drafts.update(db, draft, "status", "last_published_at")
    if draft.status == "published":  # its music can't change any more: only the published video stays
        soundtrack.discard(media.media_root(db.uid) / draft.id)
    if errors:
        raise RuntimeError("; ".join(errors))
    return sent
