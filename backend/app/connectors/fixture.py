"""Offline stand-in for an affiliate program, used until real API keys exist."""

import hashlib
import json
import random
from datetime import datetime
from decimal import Decimal

from app.connectors.base import Conversion, Offer

PAGES = 2
PER_PAGE = 5
def _cats(category_id: str | None, parents: dict[str, str], rng: random.Random) -> tuple[int, int, int]:
    """[L1, L2, 0] for an offer: in the category asked for, else one of the defaults."""
    if category_id and not category_id.isdigit():  # not one of Shopee's ids (e.g. a test's "n1")
        category_id = None
    if category_id in CATEGORIES:
        return int(category_id), rng.randrange(100700, 100800), 0
    if category_id:
        return int(parents.get(category_id, CATEGORIES[0])), int(category_id), 0
    return int(rng.choice(CATEGORIES)), rng.randrange(100700, 100800), 0


def _top_parents() -> dict[str, str]:
    """The top subcategories' parents, so new accounts' default subcategories find sample products too."""
    from app.store.categories import TOP

    return {sub: cat for cat, subs in TOP.items() for sub in subs}


def _seed() -> list[dict]:
    from app.store.categories import SEED

    return json.loads(SEED.read_text(encoding="utf-8"))


CATEGORIES = ("100636", "100630", "100631", "100632", "100637")  # the new-account defaults


class FixtureConnector:
    program = "fixture"

    def __init__(self, sub_ids: list[str] | None = None):
        # Sub-IDs of real posts, so fake conversions attribute like real ones.
        self.sub_ids = sub_ids or []

    def fetch_offers(self, keyword: str | None, page: int, *, category_id: str | None = None, ams_only: bool = False,
                     top: bool = False) -> tuple[list[Offer], bool]:
        if page > PAGES:
            return [], False
        # a keyword search keeps the values it always had; other sources get their own
        key = keyword if keyword and not ams_only else f"{keyword}|{category_id}|{ams_only}|{top}"
        rng = random.Random(f"{key}:{page}")
        more = random.Random(f"{key}:{page}:more")
        parents = {c["id"]: c["parent"] for c in _seed() if c["level"] == 2} | _top_parents()
        offers = []
        for i in range(PER_PAGE):
            ext = hashlib.sha1(f"{key}:{page}:{i}".encode()).hexdigest()[:10]
            price = Decimal(rng.randrange(990, 14990)) / 100
            offers.append(
                Offer(
                    external_id=ext,
                    title=f"{(keyword or 'Achadinho').title()} modelo {page}{i}",
                    url=f"https://shopee.com.br/product/{ext}",
                    image_url=f"https://picsum.photos/seed/{ext}/600/600",
                    price=price,
                    rating=round(rng.uniform(4.0, 5.0), 1),
                    sales=rng.randrange(10, 20000),
                    shop_name=f"Loja {rng.randrange(1, 50)}",
                    # Shopee's rate is the total: the seller's extra is inside it (same draws, same order as before)
                    commission_rate=Decimal(rng.choice(["0.03", "0.05", "0.08"]))
                    + (extra := Decimal(rng.choice(["0", "0.02", "0.05"]))),
                    extra_commission_rate=extra,
                    # their own draws, so the fields above keep the values they always had
                    category_ids=_cats(category_id, parents, more),
                    shop_type=more.choice([(), (), (1,), (2,)]),
                    discount_rate=more.choice([0, 10, 25, 40, 60, 80]),
                )
            )
        return offers, page < PAGES

    def make_link(self, product_url: str, sub_ids: list[str]) -> str:
        return f"https://s.shopee.com.br/fixture?sub={'-'.join(sub_ids)}&u={product_url}"

    def fetch_top_categories(self) -> list[tuple[str, str]]:
        return [(c["id"], c["name_en"]) for c in _seed() if c["level"] == 1]

    def fetch_feed_categories(self) -> list[tuple[str, str, str, str]]:
        top = dict(self.fetch_top_categories())
        return [(c["parent"], top[c["parent"]], c["id"], c["name_en"]) for c in _seed() if c["level"] == 2]

    def fetch_conversions(self, since: datetime, until: datetime) -> list[Conversion]:
        if not self.sub_ids:
            return []
        rng = random.Random(f"{since.date()}:{until.date()}")
        span = (until - since).total_seconds()
        out = []
        for n in range(rng.randrange(2, 6)):
            value = Decimal(rng.randrange(1990, 9990)) / 100
            out.append(
                Conversion(
                    external_order_id=f"fx-{since.date()}-{n}",
                    sub_id=rng.choice(self.sub_ids),
                    order_value=value,
                    commission=(value * Decimal("0.06")).quantize(Decimal("0.01")),
                    status="completed",
                    ordered_at=datetime.fromtimestamp(
                        since.timestamp() + rng.random() * span, tz=since.tzinfo
                    ),
                )
            )
        return out
