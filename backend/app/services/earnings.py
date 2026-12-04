from collections import defaultdict
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from app.store import Db, posts
from app.timeutil import SP, to_sp

CANCELLED = {"cancelled", "canceled", "invalid"}
CONFIRMED = "completed"  # Shopee has paid it out; any other status that isn't cancelled can still change
TOP = 10


def _ranked(totals: dict, key: str, extra: dict) -> list[dict]:
    rows = [{key: k, "commission": v[0], "orders": v[1], **extra.get(k, {})} for k, v in totals.items()]
    return sorted(rows, key=lambda r: r["commission"], reverse=True)


def _post_number(sub_id: str) -> int | None:
    tail = sub_id.rsplit("-", 1)[-1]
    return int(tail) if tail.isdigit() else None


def _counted(c, include_fixture: bool) -> bool:
    return c.status not in CANCELLED and (c.program != "fixture" or include_fixture)


def total_between(db: Db, since: datetime, until: datetime, include_fixture: bool = False) -> Decimal:
    """The commission ordered in [since, until): the total alone, for comparing periods."""
    return sum((c.commission for c in posts.conversions_between(db, since, until) if _counted(c, include_fixture)),
               Decimal(0))


def earnings(db: Db, start: date, end: date, include_fixture: bool = False) -> dict:
    """Totals from the conversions alone: each carries its post's channel and product (copied at import)."""
    since = datetime.combine(start, time(0), tzinfo=SP).astimezone(UTC)
    until = datetime.combine(end + timedelta(days=1), time(0), tzinfo=SP).astimezone(UTC)
    total = unattributed = confirmed = pending = Decimal(0)
    orders = 0
    by_program, by_channel, by_post, by_product = (defaultdict(lambda: [Decimal(0), 0]) for _ in range(4))
    by_day: dict[str, Decimal] = defaultdict(Decimal)
    post_info, product_info = {}, {}
    for c in posts.conversions_between(db, since, until):
        if not _counted(c, include_fixture):
            continue
        day = to_sp(c.ordered_at).date()
        total += c.commission
        if c.status == CONFIRMED:
            confirmed += c.commission
        else:
            pending += c.commission
        orders += 1
        by_day[day.isoformat()] += c.commission
        by_program[c.program][0] += c.commission
        by_program[c.program][1] += 1
        number = _post_number(c.sub_id) if c.sub_id else None
        if c.channel is None or number is None:
            unattributed += c.commission
            continue
        post_info[number] = {"sub_id": c.sub_id, "channel": c.channel}
        product_info[c.product_id] = {"title": c.product_title}
        for bucket, key in ((by_channel, c.channel), (by_post, number), (by_product, c.product_id)):
            bucket[key][0] += c.commission
            bucket[key][1] += 1
    return {
        "total": total,
        "confirmed": confirmed,
        "pending": pending,
        "orders": orders,
        "unattributed": unattributed,
        "by_program": _ranked(by_program, "program", {}),
        "by_channel": _ranked(by_channel, "channel", {}),
        "by_day": [{"day": d, "commission": v} for d, v in sorted(by_day.items())],
        "top_posts": _ranked(by_post, "post_id", post_info)[:TOP],
        "top_products": _ranked(by_product, "product_id", product_info)[:TOP],
    }
