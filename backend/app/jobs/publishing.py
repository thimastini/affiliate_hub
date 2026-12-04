import logging
from datetime import datetime, timedelta

import httpx

from app.connectors.base import Connector
from app.publishers.base import Publisher, SkipChannel, Transient
from app.services import bio, compose, formats, media, soundtrack
from app.services.drafts import PRICE_MAX_AGE, posting_window
from app.services.links import MANUAL, new_post, page_card
from app.store import Db, catalog, drafts, posts
from app.store.users import update_user, user
from app.timeutil import as_utc, to_sp

log = logging.getLogger(__name__)

# How late a run may still publish the closing-hour slot (cron runs every 5 min; covers a restart too).
LAST_SLOT_GRACE = timedelta(minutes=15)
# A draft whose every failure posted nothing (a rate limit, a connection that never opened) goes out again after these.
RETRY_AFTER = (timedelta(minutes=15), timedelta(hours=1), timedelta(hours=4))
# The request never reached the platform. A read timeout may have posted, so it isn't here.
NEVER_SENT = (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout)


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


def publish_due(db: Db, connector: Connector, publishers: dict[str, Publisher], now: datetime,
                draft_id: str | None = None) -> int:
    """Publish the next due, approved draft to every automatic channel (Telegram, Pinterest...).

    Each channel gets its own post and tracked link. If a channel fails for a passing reason that posted nothing,
    the draft is tried again later (RETRY_AFTER); otherwise it becomes "failed" so it can't block the queue.
    Either way a retry, automatic or by approving again, goes only to the channels it hasn't reached yet.
    Returns how many posts went out (one draft per run), so the caller knows to rebuild the link page.
    With draft_id ("Publicar agora"), that scheduled draft goes out now: its time and the posting window don't apply.
    """
    if draft_id is None and not slot_open(db, now):
        log.info("No posting slot open now")
        return 0
    if not publishers:  # the draft keeps its place: it goes out once a channel is ready
        log.info("No channel is ready: nothing goes out")
        return 0
    target = drafts.get(db, draft_id) if draft_id else None
    draft = product = None
    for d in drafts.due(db, now) if draft_id is None else [target] if target and target.status == "approved" else []:
        # Only products of the active program can get a link from this connector (ids are "<program>_<id>").
        if not d.product_id.startswith(f"{connector.program}_"):
            continue
        product = catalog.get_product(db, d.product_id)
        if product is None or product.seen_at < now - PRICE_MAX_AGE:
            d.status = "expired"  # never goes out with an older price
            log.info("“%s” expired: its price is too old", d.text[:80])
            drafts.update(db, d, "status")
            continue
        draft = d
        break
    if draft is None:
        log.info("Nothing approved is due")
        return 0
    log.info("Publishing “%s”", draft.text[:80])
    files = media.publishable(db.uid, draft)
    errors, sent, passing, real, out_before = [], 0, True, False, False
    for channel, publisher in publishers.items():
        if any(p.external_post_id != MANUAL for p in posts.for_draft(db, draft.id, channel)):
            out_before = True
            continue  # already out on this channel (a retry after another channel failed)
        chosen = formats.pick(files, draft.image_url, formats.allowed(db, channel))
        if chosen is None:
            log.info("%s: nothing in a format it allows", channel)
            continue  # nothing in a format this person allows on this channel; not a failure
        _, channel_files, image_url = chosen
        post = new_post(db, draft, product, channel, now)  # numbered before any network call
        sub_ids = [publisher.channel_code, str(post.number)]
        try:
            # A link the owner typed wins; it isn't tracked by our sub-ID.
            link = draft.link_override or connector.make_link(product.url, sub_ids)
        except Exception as exc:  # nothing was posted yet
            posts.delete(db, post.number)
            log.warning("%s: no link: %s", channel, exc)
            errors.append(f"{channel}: {exc}")
            continue
        try:
            text, extra = compose.for_channel(channel, draft, product, link)
            kwargs = {**extra, **({"files": channel_files} if channel_files else {})}
            external_id = publisher.publish(text, image_url, **kwargs)
        except SkipChannel:
            posts.delete(db, post.number)  # nothing this channel can post for this draft; not a failure
            log.info("%s: skipped", channel)
            continue
        except Exception as exc:
            posts.delete(db, post.number)
            log.warning("%s failed: %s", channel, exc)
            errors.append(f"{channel}: {exc}")
            passing = passing and isinstance(exc, (Transient, *NEVER_SENT))
            continue
        post.sub_id, post.link, post.external_post_id = "-".join(sub_ids), link, external_id
        posts.update(db, post)
        bio.add_post(db, post, draft)
        log.info("%s: posted", channel)
        sent += 1
        real = real or not external_id.startswith("dry-run-")
    if real:
        page_card(db, draft, connector, now)  # every post that went out is on the link page
    if not (sent or errors or out_before):  # every ready channel skipped it: it didn't go out, and mustn't block the queue
        errors.append("no channel could post it (none of the ready ones takes what this draft has)")
        passing = False
    if sent:
        if draft_id is None:  # "Publicar agora" is outside the schedule: the next slot keeps its time
            update_user(db, {"last_auto_post_at": now})
        draft.last_published_at = now
    retry = bool(errors) and passing and draft.retries < len(RETRY_AFTER)
    if retry:
        draft.scheduled_for = now + RETRY_AFTER[draft.retries]
        draft.retries += 1
    draft.status = "approved" if retry else "failed" if errors else "published"
    drafts.update(db, draft, "status", "last_published_at", "scheduled_for", "retries")
    if draft.status == "published":  # its music can't change any more: only the published video stays
        soundtrack.discard(media.media_root(db.uid) / draft.id)
    if errors:
        note = f" (trying again at {to_sp(draft.scheduled_for):%H:%M})" if retry else ""
        raise RuntimeError("; ".join(errors) + note)
    return sent
