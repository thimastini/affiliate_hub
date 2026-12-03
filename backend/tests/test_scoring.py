from decimal import Decimal as D

from app.services.scoring import score

# doc 18's live Top Performing sample (2026-12-03): name, rating, sales, rate, discount, price, Loja Oficial
LIVE = [
    ("Parafusadeira", 4.9, 6237, "0.13", 68, "95.99", False), ("Creatina", 4.9, 4666, "0.26", 47, "39.9", True),
    ("Kit Vonixx", 4.9, 2896, "0.14", 20, "104.11", True), ("Alvejante", 4.9, 733, "0.23", 2, "39.9", False),
    ("Jogo chaves", 4.8, 17359, "0.19", 67, "28.99", False), ("Utens. silicone", 4.8, 446, "0.21", 79, "18.9", False),
    ("Comedouro", 5.0, 103, "0.18", 6, "60.9", False), ("Power bank", 4.6, 2296, "0.28", 45, "31.99", False),
    ("Taças", 4.9, 1495, "0.13", 62, "18.89", False), ("Panelas", 4.7, 9589, "0.09", 35, "199.99", True),
    ("Cascata LED", 4.9, 1923, "0.19", 37, "62.93", False), ("Hidratante", 4.3, 433, "0.19", 35, "64.94", False),
    ("Massageador", 4.9, 363, "0.28", 45, "103.99", False), ("Fatiador", 4.8, 902, "0.09", 63, "36.99", False),
    ("Espelho", 4.9, 9121, "0.13", 33, "79.99", False),
]


def test_score_prefers_price_band_at_the_same_earnings():
    # R$ 4 a sale either way: 50 × 8% and 200 × 2%
    assert score(D("50"), 4.8, 1000, D("0.08")) > score(D("200"), 4.8, 1000, D("0.02"))


def test_score_monotonic_in_rating_sales_commission():
    base = score(D("50"), 4.5, 1000, D("0.05"))
    assert score(D("50"), 4.9, 1000, D("0.05")) > base
    assert score(D("50"), 4.5, 5000, D("0.05")) > base
    assert score(D("50"), 4.5, 1000, D("0.10")) > base


def test_a_thin_five_star_ranks_below_a_proven_four_six():
    assert score(D("39.90"), 5.0, 3, D("0.20")) < score(D("39.90"), 4.6, 5000, D("0.20"))


def test_more_reais_per_sale_ranks_higher():
    assert score(D("39.90"), 4.9, 1495, D("0.13")) < score(D("39.90"), 4.9, 1495, D("0.26"))  # same price band


def test_rates_above_fifteen_percent_still_count():
    assert score(D("40"), 4.8, 1000, D("0.15")) < score(D("40"), 4.8, 1000, D("0.58"))


def test_score_never_exceeds_one():
    assert score(D("50"), 5.0, 10**7, D("0.9"), 80, True) <= 1.0


def test_discount_and_official_shop_add_a_little():
    base = score(D("50"), 4.8, 1000, D("0.10"))
    assert 0 < score(D("50"), 4.8, 1000, D("0.10"), discount_rate=60) - base <= 0.05 + 1e-9
    assert 0 < score(D("50"), 4.8, 1000, D("0.10"), official=True) - base <= 0.05 + 1e-9


def test_doc18_live_ranking():
    ranked = sorted(LIVE, key=lambda r: -score(D(r[5]), r[1], r[2], D(r[3]), r[4], r[6]))
    names = [r[0] for r in ranked]
    assert names[0] == "Creatina"
    assert names.index("Panelas") == 6
