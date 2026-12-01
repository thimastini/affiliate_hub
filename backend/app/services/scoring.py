import math
from decimal import Decimal

PINNED_BOOST = 10.0  # all unpinned scores are <= 1, so pinned products always rank first


def score(price: Decimal, rating: float, sales: int, commission: Decimal) -> float:
    rating_norm = max(0.0, min((rating - 3.0) / 2.0, 1.0))
    sales_norm = min(math.log10(max(sales, 0) + 1) / 5, 1.0)
    commission_norm = min(float(commission) / 0.15, 1.0)
    band = 1.0 if 20 <= price <= 80 else 0.5 if price <= 150 else 0.0
    return rating_norm * 0.3 + sales_norm * 0.3 + commission_norm * 0.3 + band * 0.1
