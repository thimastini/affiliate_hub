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
    discount_rate: int = 0  # the "-68%" Shopee shows
    shop_type: tuple[int, ...] = ()  # 1 = Mall/Oficial, 2 = Preferred, 4 = Preferred Plus
    period_end: datetime | None = None  # when the offer's commission ends; None = no end
    category_ids: tuple[int, ...] = ()  # Shopee's [L1, L2, L3]
    shop_id: str = ""
    shopee_commission_rate: Decimal = Decimal(0)  # Shopee's own part of commission_rate
    price_max: Decimal | None = None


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

    def fetch_offers(self, keyword: str | None, page: int, *, category_id: str | None = None, ams_only: bool = False,
                     top: bool = False) -> tuple[list[Offer], bool]: ...

    def make_link(self, product_url: str, sub_ids: list[str]) -> str: ...

    def fetch_top_categories(self) -> list[tuple[str, str]]: ...

    def fetch_feed_categories(self) -> list[tuple[str, str, str, str]]: ...

    def fetch_conversions(self, since: datetime, until: datetime) -> list[Conversion]: ...
