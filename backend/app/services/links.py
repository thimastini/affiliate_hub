"""Tracked affiliate links, made when a post goes out.

A publisher (Telegram today) makes one when it publishes. For platforms the owner posts by hand, copying
the text is the moment it goes out: that copy makes a manual post with its own link, so sales from it
show up in Resultados like any other post. Each program's connector makes links for its own products.
"""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors.base import Connector
from app.models import Draft, Post, Product, Program

MANUAL = "manual"  # external_post_id of posts the owner publishes by hand
# Short prefix per platform in sub-IDs ("wa-17"); Telegram's matches TelegramPublisher.channel_code.
CHANNEL_CODES = {"telegram": "tg", "whatsapp": "wa", "pinterest": "pin", "instagram": "ig", "facebook": "fb", "video": "vid"}


class LinkUnavailable(Exception):
    """No connector can make a tracked link for this product."""


def manual_link(session: Session, draft: Draft, channel: str, connector: Connector, now: datetime) -> Post:
    """The manual post for this draft and platform, with the link to paste.

    Copying again returns the same post. With the owner's own link set, the post carries that link and
    no sub-ID (it isn't tracked); without it, the post gets its own tracked link. The post id is also
    the item's number on the link-in-bio page ("achado nº 42").
    """
    post = session.scalar(
        select(Post).where(Post.draft_id == draft.id, Post.channel == channel, Post.external_post_id == MANUAL)
    )
    if draft.link_override:
        post = post or Post(draft_id=draft.id, channel=channel, external_post_id=MANUAL, published_at=now)
        post.link, post.sub_id = draft.link_override, None
        session.add(post)
        session.commit()
        return post
    if post is not None and post.sub_id:
        return post
    product = session.get(Product, draft.product_id)
    program = session.get(Program, product.program_id)
    if program is None or program.name != connector.program:
        raise LinkUnavailable(f"no connector for {program.name if program else 'this program'} products yet")
    post = post or Post(draft_id=draft.id, channel=channel, external_post_id=MANUAL, published_at=now)
    session.add(post)
    session.commit()  # get the post id, and release SQLite's write lock before the network call
    sub_ids = [CHANNEL_CODES[channel], str(post.id)]
    try:
        link = connector.make_link(product.url, sub_ids)
    except Exception:
        if post.link is None:
            session.delete(post)
        session.commit()
        raise
    post.sub_id, post.link = "-".join(sub_ids), link
    session.commit()
    return post
