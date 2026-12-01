from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors.base import Connector
from app.connectors.fixture import FixtureConnector
from app.models import Conversion, Post, Program

# Shopee validates orders over weeks, so re-read a rolling window to catch status changes.
WINDOW = timedelta(days=30)


def import_conversions(session: Session, connector: Connector, now: datetime) -> int:
    if isinstance(connector, FixtureConnector):
        connector.sub_ids = list(session.scalars(select(Post.sub_id).where(Post.sub_id.is_not(None))))
    program_id = session.scalar(select(Program.id).where(Program.name == connector.program))
    count = 0
    for c in connector.fetch_conversions(now - WINDOW, now):
        row = session.scalar(
            select(Conversion).where(
                Conversion.program_id == program_id,
                Conversion.external_order_id == c.external_order_id,
                Conversion.sub_id.is_(c.sub_id) if c.sub_id is None else Conversion.sub_id == c.sub_id,
            )
        )
        if row is None:
            row = Conversion(program_id=program_id, external_order_id=c.external_order_id, sub_id=c.sub_id)
            session.add(row)
        row.order_value, row.commission = c.order_value, c.commission
        row.status, row.ordered_at = c.status, c.ordered_at
        count += 1
    session.commit()
    return count
