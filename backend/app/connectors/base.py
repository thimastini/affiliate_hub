from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Protocol


@dataclass(frozen=True)
class Offer:
    external_id: str
    title: str
    url: str
    image_url: str
    price: Decimal
    rating: float
    sales: int
    shop_name: str
    commission_rate: Decimal  # the total Shopee pays (its own part + the seller's extra)
    extra_commission_rate: Decimal  # the seller's part, already inside commission_rate


@dataclass(frozen=True)
class Conversion:
    external_order_id: str
    sub_id: str | None
    order_value: Decimal
    commission: Decimal
    status: str
    ordered_at: datetime


class Connector(Protocol):
    program: str

    def fetch_offers(self, keyword: str, page: int) -> tuple[list[Offer], bool]: ...

    def make_link(self, product_url: str, sub_ids: list[str]) -> str: ...

    def fetch_conversions(self, since: datetime, until: datetime) -> list[Conversion]: ...
