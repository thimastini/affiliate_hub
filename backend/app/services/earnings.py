from collections import defaultdict
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Conversion, Draft, Post, Product, Program
from app.timeutil import to_sp

CANCELLED = {"cancelled", "canceled", "invalid"}
TOP = 10


def _ranked(totals: dict, key: str, extra: dict) -> list[dict]:
    rows = [{key: k, "commission": v[0], "orders": v[1], **extra.get(k, {})} for k, v in totals.items()]
    return sorted(rows, key=lambda r: r["commission"], reverse=True)


def earnings(session: Session, start: date, end: date, include_fixture: bool = False) -> dict:
    programs = {p.id: p.name for p in session.scalars(select(Program))}
    posts = {
        p.sub_id: p
        for p in session.scalars(select(Post).where(Post.sub_id.is_not(None)))
    }
    total = unattributed = Decimal(0)
    orders = 0
    by_program, by_channel, by_post, by_product = (defaultdict(lambda: [Decimal(0), 0]) for _ in range(4))
    by_day: dict[str, Decimal] = defaultdict(Decimal)
    for c in session.scalars(select(Conversion)):
        day = to_sp(c.ordered_at).date()
        if not (start <= day <= end) or c.status in CANCELLED:
            continue
        program = programs[c.program_id]
        if program == "fixture" and not include_fixture:
            continue
        total += c.commission
        orders += 1
        by_day[day.isoformat()] += c.commission
        by_program[program][0] += c.commission
        by_program[program][1] += 1
        post = posts.get(c.sub_id)
        if post is None:
            unattributed += c.commission
            continue
        for bucket, key in ((by_channel, post.channel), (by_post, post.id)):
            bucket[key][0] += c.commission
            bucket[key][1] += 1
        product_id = session.scalar(select(Draft.product_id).where(Draft.id == post.draft_id))
        by_product[product_id][0] += c.commission
        by_product[product_id][1] += 1

    post_info = {
        p.id: {"sub_id": p.sub_id, "channel": p.channel} for p in posts.values() if p.id in by_post
    }
    product_info = {
        p.id: {"title": p.title}
        for p in session.scalars(select(Product).where(Product.id.in_(list(by_product))))
    }
    return {
        "total": total,
        "orders": orders,
        "unattributed": unattributed,
        "by_program": _ranked(by_program, "program", {}),
        "by_channel": _ranked(by_channel, "channel", {}),
        "by_day": [{"day": d, "commission": v} for d, v in sorted(by_day.items())],
        "top_posts": _ranked(by_post, "post_id", post_info)[:TOP],
        "top_products": _ranked(by_product, "product_id", product_info)[:TOP],
    }
