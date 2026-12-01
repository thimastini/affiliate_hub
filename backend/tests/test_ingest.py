from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.connectors.base import Offer
from app.jobs.ingest import ingest_offers, score_products
from app.models import Niche, Offer as OfferRow, Product


def offer(ext, price="49.90"):
    return Offer(ext, f"P{ext}", f"https://shopee.com.br/{ext}", "img", Decimal(price), 4.8, 100,
                 "Loja", Decimal("0.05"), Decimal("0"))


class StubConnector:
    program = "fixture"

    def __init__(self, by_keyword, fail_on=None):
        self.by_keyword = by_keyword
        self.fail_on = fail_on

    def fetch_offers(self, keyword, page):
        if keyword == self.fail_on:
            raise RuntimeError("boom")
        return (self.by_keyword.get(keyword, []) if page == 1 else []), False


def set_niche(session, keywords, enabled=True):
    niche = session.scalar(select(Niche))
    niche.keywords, niche.enabled = keywords, enabled
    session.commit()


def test_ingest_upserts_same_product_across_keywords(session):
    set_niche(session, ["a", "b"])
    n = ingest_offers(session, StubConnector({"a": [offer("1")], "b": [offer("1")]}))
    assert n == 2
    assert session.scalar(select(func.count(Product.id))) == 1
    assert session.scalar(select(func.count(OfferRow.id))) == 2


def test_ingest_skips_disabled_niches(session):
    set_niche(session, ["a"], enabled=False)
    assert ingest_offers(session, StubConnector({"a": [offer("1")]})) == 0


def test_ingest_keeps_rows_when_connector_fails_midway(session):
    set_niche(session, ["a", "b"])
    with pytest.raises(RuntimeError):
        ingest_offers(session, StubConnector({"a": [offer("1")]}, fail_on="b"))
    session.rollback()
    assert session.scalar(select(func.count(Product.id))) == 1


def test_score_products_ranks_pinned_first_and_skips_excluded(session):
    set_niche(session, ["a"])
    ingest_offers(session, StubConnector({"a": [offer("1"), offer("2", "500"), offer("3")]}))
    p1, p2, p3 = session.scalars(select(Product).order_by(Product.external_id)).all()
    p2.pinned, p3.excluded = True, True
    session.commit()
    score_products(session)
    assert p2.score > p1.score
    assert p3.score is None
