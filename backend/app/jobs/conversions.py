import logging
from collections import defaultdict
from datetime import datetime, timedelta
from decimal import Decimal

from app.connectors.base import Connector
from app.connectors.fixture import FixtureConnector
from app.services.earnings import CANCELLED
from app.store import Db, posts
from app.store.records import Conversion

log = logging.getLogger(__name__)

# Shopee validates orders over weeks (longer for imported items), so re-read a rolling window to catch status
# changes. Its report goes back "3 months", which can be as short as 90 days, so stay just inside that.
WINDOW = timedelta(days=89)


def import_conversions(db: Db, connector: Connector, now: datetime) -> int:
    if isinstance(connector, FixtureConnector):
        connector.sub_ids = [p.sub_id for p in posts.recent(db, None, 500) if p.sub_id]
    fetched = list(connector.fetch_conversions(now - WINDOW, now))
    matched = posts.by_sub_ids(db, [c.sub_id for c in fetched])
    log.info("%d orders in the last %d days; %d posts have orders", len(fetched), WINDOW.days, len(matched))
    rows = []
    for c in fetched:
        post = matched.get(c.sub_id)
        rows.append(Conversion(
            id="", program=connector.program, external_order_id=c.external_order_id, sub_id=c.sub_id,
            order_value=c.order_value, commission=c.commission, status=c.status, ordered_at=c.ordered_at,
            # copied so earnings never read posts
            channel=post.channel if post else None, category=post.category if post else None,
            product_title=post.title if post else None, product_id=post.product_id if post else None))
    posts.save_conversions(db, rows)
    # Each matched post's total, for the posts list (every order of that sub-ID, not just this window).
    totals: dict[str, Decimal] = defaultdict(Decimal)
    for c in posts.conversions_for(db, list(matched)):
        if c.status not in CANCELLED:
            totals[c.sub_id] += c.commission
    for sub_id, post in matched.items():
        if post.commission != totals[sub_id]:
            post.commission = totals[sub_id]
            posts.update(db, post)
    return len(fetched)
