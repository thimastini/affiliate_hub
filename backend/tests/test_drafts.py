from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select

from app.jobs.drafting import build_drafts
from app.jobs.ingest import ingest_offers, score_products
from app.models import Draft, Product
from app.connectors.fixture import FixtureConnector
from app.services.drafts import expire_stale_drafts, format_brl

SEEN = datetime(2026, 12, 1, 15, 0, tzinfo=UTC)


def test_format_brl_thousands():
    assert format_brl(Decimal("1234.5")) == "R$ 1.234,50"


def ingest(session):
    c = FixtureConnector()
    ingest_offers(session, c)
    score_products(session)


def test_build_drafts_no_duplicates(session):
    ingest(session)
    created = build_drafts(session, per_niche=5)
    assert created == 5
    assert build_drafts(session, per_niche=5) == 5  # next-best products, never the same ones
    drafts = session.scalars(select(Draft)).all()
    assert len(drafts) == 10
    assert len({d.product_id for d in drafts}) == 10
    assert all(d.status == "pending" and d.channel == "telegram" for d in drafts)


def test_build_drafts_picks_highest_scores(session):
    ingest(session)
    build_drafts(session, per_niche=3)
    picked = {d.product_id for d in session.scalars(select(Draft))}
    top3 = set(session.scalars(select(Product.id).order_by(Product.score.desc()).limit(3)))
    assert picked == top3


def make_draft(session, status, approved_hours_ago):
    product = session.scalar(select(Product))
    d = Draft(product_id=product.id, channel="telegram", text="t", status=status,
              approved_at=SEEN - timedelta(hours=approved_hours_ago),
              created_at=SEEN - timedelta(hours=approved_hours_ago))
    session.add(d)
    session.commit()
    return d


def test_expire_approved_when_price_older_than_48h(session):
    from app.models import Offer

    ingest(session)
    approved = make_draft(session, "approved", 1)
    pending = make_draft(session, "pending", 49)
    for o in session.scalars(select(Offer)):
        o.seen_at = SEEN - timedelta(hours=47)
    session.commit()
    assert expire_stale_drafts(session, SEEN) == 0
    for o in session.scalars(select(Offer)):
        o.seen_at = SEEN - timedelta(hours=49)
    session.commit()
    assert expire_stale_drafts(session, SEEN) == 1
    assert (approved.status, pending.status) == ("expired", "pending")
