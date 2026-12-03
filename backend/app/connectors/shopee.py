"""Shopee Affiliate Open API (Brazil) client.

Query shapes, field names and the signature format come from community SDKs and are
unverified against Shopee's official doc; check them on the first live call.
"""

import hashlib
import json
import time
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal

import httpx

from app import net
from app.connectors.base import Conversion, Offer

ENDPOINT = "https://open-api.affiliate.shopee.com.br/graphql"
RATE_LIMIT_CODE = 10030
SYSTEM_ERROR_CODE = 10000  # Shopee fails a good share of requests with it now and then; the next try usually works
RETRYABLE = {RATE_LIMIT_CODE, SYSTEM_ERROR_CODE}
BACKOFF = (1, 2, 4, 8, 16)  # 6 tries over ~31 s: Shopee's System Errors come in streaks of several seconds


class ShopeeError(Exception):
    def __init__(self, message: str, code: int | None = None):
        super().__init__(f"{message} (code {code})" if code else message)
        self.code = code


def sign(app_id: str, secret: str, payload: str, ts: int) -> str:
    signature = hashlib.sha256(f"{app_id}{ts}{payload}{secret}".encode()).hexdigest()
    return f"SHA256 Credential={app_id}, Timestamp={ts}, Signature={signature}"


def _lit(value) -> str:
    """GraphQL literal: JSON string/number/list syntax is valid GraphQL for these args."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _dec(value) -> Decimal:
    return Decimal(str(value)) if value not in (None, "") else Decimal(0)


FEED_PAGE = 500  # rows per feed call
NO_END = 32503651199  # periodEndTime for an offer with no end date (year 3000)


def _end(value) -> datetime | None:
    return None if not value or not 0 < int(value) < NO_END else datetime.fromtimestamp(int(value), UTC)  # 0: unset


class ShopeeConnector:
    program = "shopee"

    def __init__(
        self,
        app_id: str,
        secret: str,
        client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.app_id = app_id
        self.secret = secret
        self.client = client or httpx.Client(timeout=20)
        self.sleep = sleep

    def _query(self, query: str) -> dict:
        """Every call is a read or a short link (harmless to make twice), so passing failures are tried again."""
        payload = json.dumps({"query": query}, ensure_ascii=False, separators=(",", ":"))
        for attempt in range(len(BACKOFF) + 1):
            headers = {  # signed on each try: the signature carries the time
                "Authorization": sign(self.app_id, self.secret, payload, int(time.time())),
                "Content-Type": "application/json",
            }
            wait = BACKOFF[min(attempt, len(BACKOFF) - 1)]
            try:
                resp = self.client.post(ENDPOINT, content=payload.encode(), headers=headers)
            except httpx.TimeoutException:
                raise  # already waited 20 s: repeating it across a daily search's ~100 calls could take hours
            except httpx.TransportError as exc:  # a dropped or refused connection
                error, retry = exc, True
            else:
                if resp.status_code == 429 or resp.status_code in net.TRANSIENT:
                    error = ShopeeError(f"HTTP {resp.status_code}", RATE_LIMIT_CODE if resp.status_code == 429 else None)
                    retry, wait = True, max(wait, min(net.retry_after(resp) or 0, net.BACKOFF_CAP))
                else:
                    resp.raise_for_status()
                    body = resp.json()
                    if not body.get("errors"):
                        return body["data"]
                    err = body["errors"][0]
                    error = ShopeeError(err.get("message", "error"), (err.get("extensions") or {}).get("code"))
                    retry = error.code in RETRYABLE
            if not retry or attempt == len(BACKOFF):
                error.tries = attempt + 1
                raise error
            self.sleep(wait)
        raise AssertionError("unreachable")

    def fetch_offers(self, keyword: str | None, page: int, *, category_id: str | None = None, ams_only: bool = False,
                     top: bool = False) -> tuple[list[Offer], bool]:
        """One page of offers: Top Performing, a category's best sellers, or a keyword search.

        A whole (L1) category lists by sales only with isAMSOffer; without it Shopee answers 10000 (doc 17).
        """
        seller = ",isAMSOffer:true" if ams_only else ""
        if top:
            source = "listType:2"
        elif category_id:
            source = f"productCatId:{int(category_id)},sortType:2{seller}"
        else:
            source = f"keyword:{_lit(keyword)}" + (f",sortType:2{seller}" if ams_only else "")
        data = self._query(
            f"{{productOfferV2({source},page:{page},limit:50){{"
            "nodes{itemId productName productLink offerLink imageUrl priceMin sales "
            "ratingStar shopName commissionRate sellerCommissionRate priceDiscountRate shopType periodEndTime "
            "productCatIds shopId shopeeCommissionRate priceMax} "
            "pageInfo{hasNextPage}}}"
        )["productOfferV2"]
        offers = [
            Offer(
                external_id=str(n["itemId"]),
                title=n["productName"],
                url=n["productLink"],
                image_url=n.get("imageUrl") or "",
                price=_dec(n.get("priceMin")),
                rating=float(n.get("ratingStar") or 0),
                sales=int(n.get("sales") or 0),
                shop_name=n.get("shopName") or "",
                commission_rate=_dec(n.get("commissionRate")),
                extra_commission_rate=_dec(n.get("sellerCommissionRate")),
                discount_rate=int(n.get("priceDiscountRate") or 0),
                shop_type=tuple(int(t) for t in n.get("shopType") or ()),
                period_end=_end(n.get("periodEndTime")),
                category_ids=tuple(int(c) for c in n.get("productCatIds") or ()),
                shop_id=str(n.get("shopId") or ""),
                shopee_commission_rate=_dec(n.get("shopeeCommissionRate")),
                price_max=_dec(n["priceMax"]) if n.get("priceMax") not in (None, "") else None,
            )
            for n in data["nodes"]
        ]
        return offers, bool(data["pageInfo"]["hasNextPage"])

    def fetch_top_categories(self) -> list[tuple[str, str]]:
        """Shopee's top-level categories (id, English name), from its category offers."""
        out, page = [], 1
        while True:
            data = self._query(f"{{shopeeOfferV2(page:{page},limit:50){{nodes{{offerName offerType categoryId}}"
                               "pageInfo{hasNextPage}}}")["shopeeOfferV2"]
            out += [(str(n["categoryId"]), n["offerName"].removeprefix("- - ").strip())
                    for n in data["nodes"] if n.get("offerType") == 2 and n.get("categoryId")]
            if not data["pageInfo"]["hasNextPage"]:
                return out
            page += 1

    def fetch_feed_categories(self) -> list[tuple[str, str, str, str]]:
        """Every (L1 id, L1 name, L2 id, L2 name) in the FULL product feeds (about 220 calls for 110k rows)."""
        feeds = self._query("{listItemFeeds{feeds{datafeedId}}}")["listItemFeeds"]["feeds"]
        found: dict[tuple[str, str, str, str], None] = {}
        for feed in (f["datafeedId"] for f in feeds if "_FULL_" in (f.get("datafeedId") or "")):
            offset = 0
            while True:
                data = self._query(f"{{getItemFeedData(datafeedId:{_lit(feed)},offset:{offset},limit:{FEED_PAGE}){{"
                                   "rows{columns}pageInfo{hasMore}}}")["getItemFeedData"]
                for row in data["rows"]:
                    c = json.loads(row["columns"])
                    if c.get("global_catid1") and c.get("global_catid2"):
                        found[(str(c["global_catid1"]), c.get("global_category1") or "",
                               str(c["global_catid2"]), c.get("global_category2") or "")] = None
                if not data["pageInfo"]["hasMore"]:
                    break
                offset += FEED_PAGE
        return list(found)

    def make_link(self, product_url: str, sub_ids: list[str]) -> str:
        data = self._query(
            f"mutation{{generateShortLink(input:{{originUrl:{_lit(product_url)},"
            f"subIds:{_lit(sub_ids)}}}){{shortLink}}}}"
        )
        return data["generateShortLink"]["shortLink"]

    def fetch_conversions(self, since: datetime, until: datetime) -> list[Conversion]:
        out: list[Conversion] = []
        scroll = ""
        while True:
            scroll_arg = f",scrollId:{_lit(scroll)}" if scroll else ""
            data = self._query(
                f"{{conversionReport(purchaseTimeStart:{int(since.timestamp())},"
                f"purchaseTimeEnd:{int(until.timestamp())},limit:500{scroll_arg}){{"
                "nodes{purchaseTime utmContent orders{orderId orderStatus "
                "items{itemTotalCommission actualAmount}}} pageInfo{hasNextPage scrollId}}}"
            )["conversionReport"]
            for node in data["nodes"]:
                ordered_at = datetime.fromtimestamp(int(node["purchaseTime"]), tz=UTC)
                sub_id = node.get("utmContent") or None
                for order in node.get("orders") or []:
                    items = order.get("items") or []
                    out.append(
                        Conversion(
                            external_order_id=str(order["orderId"]),
                            sub_id=sub_id,
                            order_value=sum((_dec(i.get("actualAmount")) for i in items), Decimal(0)),
                            commission=sum(
                                (_dec(i.get("itemTotalCommission")) for i in items), Decimal(0)
                            ),
                            status=str(order.get("orderStatus") or "").lower(),
                            ordered_at=ordered_at,
                        )
                    )
            if not data["pageInfo"].get("hasNextPage"):
                return out
            scroll = data["pageInfo"]["scrollId"]
