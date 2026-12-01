from decimal import Decimal as D

from app.services.scoring import score


def test_score_prefers_price_band():
    assert score(D("50"), 4.8, 1000, D("0.08")) > score(D("200"), 4.8, 1000, D("0.08"))


def test_score_monotonic_in_rating_sales_commission():
    base = score(D("50"), 4.5, 1000, D("0.05"))
    assert score(D("50"), 4.9, 1000, D("0.05")) > base
    assert score(D("50"), 4.5, 5000, D("0.05")) > base
    assert score(D("50"), 4.5, 1000, D("0.10")) > base
