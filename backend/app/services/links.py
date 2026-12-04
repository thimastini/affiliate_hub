"""Tracked affiliate links, made when a post goes out.

A publisher (Telegram today) makes one when it publishes. For platforms the owner posts by hand, copying
the text is the moment it goes out: that copy makes a manual post with its own link, so sales from it
show up in Resultados like any other post. Each program's connector makes links for its own products.
"""

import logging
from datetime import datetime

from app.connectors.base import Connector
from app.services import bio, compose
from app.store import Db, catalog, categories, posts
from app.store.records import Draft, Post, Product

log = logging.getLogger(__name__)
MANUAL = "manual"  # external_post_id of posts the owner publishes by hand
PAGE = "page"  # the link page's own post for a draft that went out only where the page lists nothing
# Short prefix per platform in sub-IDs ("wa-17"); Telegram's matches TelegramPublisher.channel_code.
CHANNEL_CODES = {"telegram": "tg", "whatsapp": "wa", "pinterest": "pin", "instagram": "ig", "facebook": "fb", "video": "vid",
                 PAGE: "pg"}


class LinkUnavailable(Exception):
    """No connector can make a tracked link for this product."""


def new_post(db: Db, draft: Draft, product: Product, channel: str, now: datetime, **fields) -> Post:
    """A numbered post carrying what the link page and earnings show, so they never look the draft up."""
    return posts.create(db, Post(
        number=0, draft_id=draft.id, channel=channel, published_at=now, title=product.title,
        price=compose.price_and_date(draft, product)[0], image_url=draft.image_url or product.image_url,
        category=categories.name(db.client, product.category_id), headline=draft.headline, program=product.program,
        product_id=product.id, **fields))


def manual_link(db: Db, draft: Draft, channel: str, connector: Connector, now: datetime) -> Post:
    """The manual post for this draft and platform, with the link to paste.

    Copying again returns the same post. With the owner's own link set, the post carries that link and
    no sub-ID (it isn't tracked); without it, the post gets its own tracked link. The post number is also
    the item's number on the link-in-bio page ("achado nº 42").
    """
    post = next((p for p in posts.for_draft(db, draft.id, channel) if p.external_post_id == MANUAL), None)
    product = catalog.get_product(db, draft.product_id)
    if draft.link_override:
        post = post or new_post(db, draft, product, channel, now, external_post_id=MANUAL)
        post.link, post.sub_id = draft.link_override, None
        posts.update(db, post)
        return post
    if post is not None and post.sub_id:
        return post
    if product.program != connector.program:
        raise LinkUnavailable(f"no connector for {product.program} products yet")
    created = post is None
    post = post or new_post(db, draft, product, channel, now, external_post_id=MANUAL)  # numbered before the call
    sub_ids = [CHANNEL_CODES[channel], str(post.number)]
    try:
        link = connector.make_link(product.url, sub_ids)
    except Exception:
        if created:
            posts.delete(db, post.number)
        raise
    post.sub_id, post.link = "-".join(sub_ids), link
    posts.update(db, post)
    return post


def page_card(db: Db, draft: Draft, connector: Connector, now: datetime) -> None:
    """Put a draft that went out on the link page, if none of its posts is there yet (Telegram, WhatsApp...).

    The card gets the page's own tracked link, so its sales aren't credited to another channel's post. Never raises.
    """
    if any(bio.page_for(p.channel) and p.external_post_id and not p.external_post_id.startswith("dry-run-")
           for p in posts.for_draft(db, draft.id)):
        return
    try:
        bio.add_post(db, manual_link(db, draft, PAGE, connector, now), draft)
    except Exception:
        log.exception("could not put draft %s on the link page", draft.id)
