"""How good a product is to post: an estimate of expected earnings per post (docs/18-product-floors-and-scoring.md)."""

import math
from decimal import Decimal

PINNED_BOOST = 10.0  # all unpinned scores are <= 1, so pinned products always rank first
TYPICAL_RATING = 4.5  # what a rating backed by few sales is pulled towards
RATING_DAMPING = 100  # sales it takes for the product's own rating to count as much as the typical one


def score(price: Decimal, rating: float, sales: int, commission_rate: Decimal, discount_rate: int = 0,
          official: bool = False) -> float:
    sales = max(sales, 0)
    shrunk = (sales * rating + RATING_DAMPING * TYPICAL_RATING) / (sales + RATING_DAMPING)
    trust = max(0.0, min((shrunk - 4.0) / 0.8, 1.0))  # anything above 4.8 counts the same
    demand = min(math.log10(sales + 1) / 5, 1.0)
    earnings = min(math.log1p(float(price * commission_rate)) / math.log(21), 1.0)  # R$ 20+ a sale = 1
    band = 1.0 if 20 <= price <= 80 else 0.5 if price <= 150 else 0.0  # impulse prices sell more often
    deal = min(max(discount_rate, 0) / 60, 1.0)
    return trust * 0.25 + demand * 0.30 + earnings * 0.25 + band * 0.10 + deal * 0.05 + (0.05 if official else 0.0)
