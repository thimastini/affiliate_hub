import hashlib
import json
from datetime import UTC, datetime
from decimal import Decimal

import httpx
import pytest

from app.connectors.shopee import ShopeeConnector, ShopeeError, sign


def make(handler, sleeps=None):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    sleeps = [] if sleeps is None else sleeps
    return ShopeeConnector("app", "secret", client=client, sleep=sleeps.append)


def gql(data):
    return httpx.Response(200, json={"data": data})


def test_sign_format():
    expected = hashlib.sha256(b'a1700000000{"q":1}s').hexdigest()
    assert sign("a", "s", '{"q":1}', 1700000000) == (
        f"SHA256 Credential=a, Timestamp=1700000000, Signature={expected}"
    )


NODE = {
    "itemId": 123,
    "productName": "Organizador",
    "productLink": "https://shopee.com.br/p/123",
    "offerLink": "https://s.shopee.com.br/abc",
    "imageUrl": "https://img/1.jpg",
    "priceMin": "29.9",
    "sales": 1500,
    "ratingStar": "4.8",
    "shopName": "Loja",
    "commissionRate": "0.05",
    "sellerCommissionRate": "0.02",
}


def test_fetch_offers_parses_nodes():
    def handler(req):
        return gql({"productOfferV2": {"nodes": [NODE], "pageInfo": {"hasNextPage": True}}})

    offers, has_next = make(handler).fetch_offers("organizador", 1)
    assert has_next is True
    (o,) = offers
    assert o.external_id == "123"
    assert o.price == Decimal("29.9")
    assert o.rating == 4.8
    assert o.commission_rate == Decimal("0.05")
    assert o.extra_commission_rate == Decimal("0.02")



def test_offers_carry_discount_shop_type_period_and_categories():
    node = {**NODE, "priceDiscountRate": 68, "shopType": [1], "periodEndTime": 1798772399,
            "productCatIds": [100636, 100717, 0], "shopId": 123, "shopeeCommissionRate": "0.03", "priceMax": "59.90"}

    def handler(req):
        return gql({"productOfferV2": {"nodes": [node], "pageInfo": {"hasNextPage": False}}})

    (o,), _ = make(handler).fetch_offers("organizador", 1)
    assert o.discount_rate == 68 and o.shop_type == (1,)
    assert o.period_end == datetime.fromtimestamp(1798772399, UTC)
    assert o.category_ids == (100636, 100717, 0) and o.shop_id == "123"
    assert o.shopee_commission_rate == Decimal("0.03") and o.price_max == Decimal("59.90")


def test_year_3000_means_no_end():
    def handler(req):
        return gql({"productOfferV2": {"nodes": [{**NODE, "periodEndTime": 32503651199}],
                                       "pageInfo": {"hasNextPage": False}}})

    (o,), _ = make(handler).fetch_offers("organizador", 1)
    assert o.period_end is None

def test_request_is_signed():
    seen = {}

    def handler(req):
        seen["auth"] = req.headers["Authorization"]
        seen["body"] = req.content.decode()
        return gql({"productOfferV2": {"nodes": [], "pageInfo": {"hasNextPage": False}}})

    make(handler).fetch_offers("x", 1)
    assert seen["auth"].startswith("SHA256 Credential=app, Timestamp=")
    ts = seen["auth"].split("Timestamp=")[1].split(",")[0]
    assert seen["auth"] == sign("app", "secret", seen["body"], int(ts))
    assert json.loads(seen["body"])["query"]


def test_graphql_error_raises():
    sleeps = []

    def handler(req):
        return httpx.Response(
            200, json={"errors": [{"message": "rate limit", "extensions": {"code": 10030}}]}
        )

    with pytest.raises(ShopeeError) as e:
        make(handler, sleeps).fetch_offers("x", 1)
    assert e.value.code == 10030
    assert sleeps == [1, 2, 4, 8, 16]  # Shopee's failures come in streaks of several seconds
    assert e.value.tries == 6


def test_shopee_system_errors_are_retried():
    """Shopee answers about 4 in 10 requests with a passing "System Error" (10000); the next try usually works."""
    sleeps, answers = [], iter([10000, 10000, None])

    def handler(req):
        code = next(answers)
        if code:
            return httpx.Response(200, json={"errors": [{"message": "System Error", "extensions": {"code": code}}]})
        return gql({"productOfferV2": {"nodes": [], "pageInfo": {"hasNextPage": False}}})

    assert make(handler, sleeps).fetch_offers("x", 1) == ([], False)
    assert sleeps == [1, 2]


def test_gateway_errors_and_dropped_connections_are_retried():
    """Every Shopee call is a read (or a short link, harmless to make twice), so it is safe to repeat."""
    sleeps, answers = [], iter(["dropped", 503, None])

    def handler(req):
        answer = next(answers)
        if answer == "dropped":
            raise httpx.RemoteProtocolError("Server disconnected without sending a response", request=req)
        if answer:
            return httpx.Response(answer, text="<html>busy</html>")
        return gql({"productOfferV2": {"nodes": [], "pageInfo": {"hasNextPage": False}}})

    assert make(handler, sleeps).fetch_offers("x", 1) == ([], False)
    assert sleeps == [1, 2]


def test_a_refused_or_timed_out_request_is_not_repeated():
    """A timeout already took 20 s; repeating it on the ~100 calls of a daily search could take hours."""
    sleeps = []
    with pytest.raises(httpx.HTTPStatusError):
        make(lambda r: httpx.Response(400, text="bad"), sleeps).fetch_offers("x", 1)

    def slow(req):
        raise httpx.ReadTimeout("slow", request=req)

    with pytest.raises(httpx.ReadTimeout):
        make(slow, sleeps).fetch_offers("x", 1)
    assert sleeps == []


def test_non_retryable_error_raises_immediately():
    sleeps = []

    def handler(req):
        return httpx.Response(200, json={"errors": [{"message": "bad", "extensions": {"code": 10020}}]})

    with pytest.raises(ShopeeError):
        make(handler, sleeps).fetch_offers("x", 1)
    assert sleeps == []


def test_make_link():
    def handler(req):
        query = json.loads(req.content)["query"]
        assert 'subIds:["tg","142"]' in query
        assert 'originUrl:"https://shopee.com.br/p/1"' in query
        return gql({"generateShortLink": {"shortLink": "https://s.shopee.com.br/xyz"}})

    assert make(handler).make_link("https://shopee.com.br/p/1", ["tg", "142"]) == (
        "https://s.shopee.com.br/xyz"
    )


def test_conversions_sub_id_from_utm_content():
    def node(order, utm):
        return {
            "purchaseTime": 1764590400,
            "utmContent": utm,
            "orders": [
                {
                    "orderId": order,
                    "orderStatus": "COMPLETED",
                    "items": [{"itemTotalCommission": "1.5", "actualAmount": "30"}],
                }
            ],
        }

    def handler(req):
        return gql(
            {
                "conversionReport": {
                    "nodes": [node("A", "tg-142"), node("B", ""), node("C", None)],
                    "pageInfo": {"hasNextPage": False, "scrollId": None},
                }
            }
        )

    convs = make(handler).fetch_conversions(
        datetime(2026, 11, 1, tzinfo=UTC), datetime(2026, 12, 1, tzinfo=UTC)
    )
    by_id = {c.external_order_id: c for c in convs}
    assert by_id["A"].sub_id == "tg-142"
    assert by_id["A"].commission == Decimal("1.5")
    assert by_id["A"].order_value == Decimal("30")
    assert by_id["B"].sub_id is None
    assert by_id["C"].sub_id is None


def test_top_categories_come_from_shopee_offers_with_plain_names():
    def handler(req):
        body = json.loads(req.content)["query"]
        page = 2 if "page:2" in body else 1
        nodes = [{"offerName": "- - Health", "offerType": 2, "categoryId": 100001},
                 {"offerName": "Campanha", "offerType": 1, "categoryId": None}] if page == 1 else \
                [{"offerName": "- - Pets", "offerType": 2, "categoryId": 100631}]
        return gql({"shopeeOfferV2": {"nodes": nodes, "pageInfo": {"hasNextPage": page == 1}}})

    assert make(handler).fetch_top_categories() == [("100001", "Health"), ("100631", "Pets")]


def test_feed_categories_read_every_full_feed_page():
    seen = []

    def handler(req):
        body = json.loads(req.content)["query"]
        if "listItemFeeds" in body:
            return gql({"listItemFeeds": {"feeds": [{"datafeedId": "1_FULL_2026-12-02"}, {"datafeedId": "1_DELTA_2026-12-02"}]}})
        seen.append(body)
        offset = 500 if "offset:500" in body else 0
        row = {"global_catid1": 100636, "global_category1": "Home & Living",
               "global_catid2": 100709 + offset, "global_category2": f"Sub {offset}"}
        return gql({"getItemFeedData": {"rows": [{"columns": json.dumps(row)}],
                                        "pageInfo": {"hasMore": offset == 0}}})

    found = make(handler).fetch_feed_categories()
    assert found == [("100636", "Home & Living", "100709", "Sub 0"), ("100636", "Home & Living", "101209", "Sub 500")]
    assert len(seen) == 2 and all("1_FULL_2026-12-02" in q for q in seen)  # DELTA feeds aren't read


@pytest.mark.parametrize(("args", "expect"), [
    ({"category_id": "100636", "ams_only": True}, "productCatId:100636,sortType:2,isAMSOffer:true,page:1,limit:50"),
    ({"category_id": "100709"}, "productCatId:100709,sortType:2,page:1,limit:50"),
    ({"top": True}, "listType:2,page:1,limit:50"),
    ({"keyword": "toalha", "ams_only": True}, 'keyword:"toalha",sortType:2,isAMSOffer:true,page:1,limit:50'),
    ({"keyword": "toalha"}, 'keyword:"toalha",page:1,limit:50'),
])
def test_each_source_asks_shopee_its_own_way(args, expect):
    asked = []

    def handler(req):
        asked.append(json.loads(req.content)["query"])
        return gql({"productOfferV2": {"nodes": [], "pageInfo": {"hasNextPage": False}}})

    make(handler).fetch_offers(args.pop("keyword", None), 1, **args)
    assert f"productOfferV2({expect})" in asked[0]


@pytest.mark.parametrize("value", ["0", 0, "", None])
def test_an_unset_period_end_means_no_end(value):
    from app.connectors.shopee import _end

    assert _end(value) is None
