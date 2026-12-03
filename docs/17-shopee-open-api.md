---
title: Shopee Affiliate Open API, what it offers and how to get the most from it
description: Everything the Brazil Open API can do, checked with live calls; its limits; how each affiliate-portal page maps to it; what the hub uses today; the bugs that turned up; and a ranked list of what to build next.
tags: [shopee, shopee-open-api, graphql, discovery, scoring, links, sub-id, conversions, product-feed]
last_verified: 2026-12-03
confidence: high for the API surface (official doc, Shopee's explorer, live introspection and calls); medium for the value estimates
sources:
  - https://affiliate.shopee.com.br/open_api/list (official API list, read while signed in, 2026-12-03)
  - https://affiliate.shopee.com.br/open_api/document?type=overview (rate limit, scrollId, time range)
  - https://affiliate.shopee.com.br/open_api/document?type=authentication
  - https://affiliate.shopee.com.br/open_api/document?type=request_response (error codes)
  - https://affiliate.shopee.com.br/open_api/list?type=update_instructions (changelog, Product Feed 2026-03-05)
  - https://open-api.affiliate.shopee.com.br/explorer/v2 (Shopee's own explorer)
  - https://help.shopee.com.br/portal/10/article/173243 (building tracked links without the API)
  - Live GraphQL introspection and read-only calls with the account's own keys, 2026-12-03
  - Affiliate portal pages: Shopee Offer, Commissions XTRA, Product Offer, Exclusive Offers, Affiliate Campaigns, Product Feed, Click Report
---

# Shopee Affiliate Open API

> Confidence key:
> - **[official]**: Shopee's API doc, explorer or help center for Brazil.
> - **[live]**: seen in a real call with our keys on 2026-12-03.
> - **[inferred]**: our reading, not yet confirmed.

## TL;DR

1. **We use 3 of the API's 9 useful operations:** a keyword search, one short link per post, and the conversion report [official, live].
2. **Bug, confirmed [live]: we double-count the seller's commission.**
   - `commissionRate` is already the **total**. A real product returned `commissionRate 0.58` = `shopeeCommissionRate 0.03` + `sellerCommissionRate 0.55`.
   - The score adds `sellerCommissionRate` on top anyway, and so does the Produtos page ("+X% extra").
3. **Bug [official]: late order changes are missed.** We re-read only 30 days of orders; Shopee allows 3 months.
4. **The best new product source is Shopee's "Top Performing" list** (`listType: 2`):
   - 15 of 15 products were best-sellers rated 4.6-4.9, paying 9-28% commission, with 2-79% discounts [live];
   - they're the same products as the portal's Product Offer tab.
   - Close behind: **XTRA products sorted by sales** (`isAMSOffer + sortType 2`) [live].
5. **Don't sort by commission.** It surfaces junk: 55% offers on items with 0 sales and no rating, and shops at 67-83% that cover only part of their catalog [live].
6. **Links can stop failing.**
   - `generateBatchShortLink` works in Brazil [live]: 50 links per call, and its long link carries the affiliate id.
   - Shopee documents building a tracked link **without any API call** [official].
   - Together, these remove publishing's dependence on Shopee's 10000 errors.
7. **Product Feed is smaller than expected.**
   - 10k ("Shopee Brasil") and 100k ("Shopee Oficial BR") products, with a daily delta [live].
   - It has price, sale price, discount and rating, but **no commission and no sales**. It's good for price history later, not for picking products.
8. **Rate limit: 8000 calls an hour** per app [official]. Everything below fits easily.

## What the API has (Brazil)

**Endpoint:** `POST https://open-api.affiliate.shopee.com.br/graphql`, JSON `{"query", "variables"}`. Answers are always HTTP 200; errors are in `errors[].extensions.code` [official].

| Operation | What it returns | Portal page | Hub today |
|---|---|---|---|
| `productOfferV2` | Products: price range, sales, rating, commission split, discount, shop type, category ids, offer period | Product Offer (All / Commissions XTRA / Top Performing) | **Yes**, keyword search only, 9 of 24 fields |
| `shopOfferV2` | Shops with seller-funded commission: rate, budget left, share of products covered, rating, banners | Commissions XTRA | No |
| `shopeeOfferV2` | Shopee's own offers. In BR: 30 categories, all 5% [live] | Shopee Offer | No |
| `listItemFeeds` / `getItemFeedData` | Daily catalog files (FULL, then DELTA rows marked NEW/UPDATE/DELETE), 500 rows per page | Creative → Product Feed | No |
| `generateShortLink` | One short link with up to 5 sub-IDs | Custom Link | **Yes**, one per channel per post |
| `generateBatchShortLink` | Up to 50 links per call, each with its **long** link and its own success/error. In the explorer, not the doc; works in BR [live] | Custom Link → Batch Get Link | No |
| `conversionReport` | Orders by purchase or completion time, down to the item | Conversion Report | **Yes**, order totals only |
| `validatedReport` | The orders behind one payout, by `validationId` (copied from Commission Bill) | Commission Bill | No |

**Also in the schema, but not for us** [live introspection]:
- `productOffer`, `brandOffer` and `shopeeOffer` (v1) answer "offerV1 API has already deprecated".
- `checkAffiliateId`, `syncAffiliateStatus` and `partnerOrderReport` are for affiliate networks and partners.

### `productOfferV2` [official, live]

**Filters:**
- `keyword`, `itemId`, `shopId`
- `productCatId` (level 1, 2 or 3)
- `isAMSOffer`: only products with seller commission
- `isKeySeller`
- `sortType`:
  - 1 = relevance (keyword only)
  - 2 = most sold
  - 3 / 4 = price, high to low / low to high
  - 5 = highest commission
- `listType` with `matchId`:
  - 0 = recommendations
  - 2 = **Top Performing**
  - 3 / 4 = a category, with `matchId` = the category id
  - 5 = a shop, with `matchId` = the shop id
  - 1 and 6 are being removed
- A `listType` query takes no other filter.

**Fields:**
- **`commissionRate`**: the total. **`shopeeCommissionRate`** + **`sellerCommissionRate`**: its parts.
- **`commission`** = `priceMin × commissionRate`, in reais.
- `priceMin`, `priceMax`
- `priceDiscountRate`: the "-68%" on Shopee
- `sales`, `ratingStar` ("0" when unrated)
- `productCatIds`: [L1, L2, L3]
- `shopId`, `shopName`
- `shopType`: [] = regular, 1 = Mall/Oficial, 2 = Preferred, 4 = Preferred Plus
- `periodStartTime` / `periodEndTime`: `32503651199` (year 3000) means no end date.

**What real data looks like [live]:**
- Shopee's own part is 3% on most items, 6% on some (e.g. supplements, Mall cookware).
- Everything above that is the seller's Comissão Extra.

### `shopOfferV2` [official, live]

- **Sort:** 1 = latest, 2 = highest commission, 3 = popular.
- **Filters:** `shopType`, `isKeySeller`, `sellerCommCoveRatio`.
- **Fields:**
  - `commissionRate`
  - `remainingBudget`: 0 = no limit, 3 = more than 50% left, 2 = less than 50%, 1 = less than 30%
  - `sellerCommCoveRatio`: share of the shop's products with the extra commission
  - `ratingStar`, `shopType`, the offer period, `bannerInfo`
- **What real data looks like [live]:**
  - All 20 shops seen had `remainingBudget 0` (no limit).
  - "Highest commission" gave small shops at 67-83%.
  - "Popular" gave very new shops rated 5.0 at 7-21%.
  - Neither list looks like a reliable source by itself.

### `conversionReport` [official, live introspection]

- **Filters:**
  - purchase time **or** completion time
  - shop, order or product
  - category L1 to L3
  - `orderStatus`, `buyerType`, `attributionType`, `device`, `fraudStatus`, `campaignType`
- **Per conversion:**
  - `purchaseTime`, `clickTime`
  - `totalCommission` and `netCommission` (after an MCN fee, if any)
  - `buyerType` (NEW/EXISTING), `utmContent` (the sub-IDs), `device`, `referrer`, `productType`
- **Per item:**
  - `itemId`, `qty`, `actualAmount`, `itemPrice`
  - the commission split
  - `displayItemStatus` (TO_BE_COMPLETED, COMPLETED, CANCEL, COMPLETED_PARTIAL_REFUNDED)
  - `itemNotes`, `fraudStatus`, **`fraudReason`** (not in the doc)
  - `attributionType` (ORDERED_IN_SAME_SHOP / ORDERED_IN_DIFFERENT_SHOP)
  - `channelType`, `completeTime`, `campaignType`
- **Differences from the doc:**
  - In Brazil `campaignType` exists **only on items**. Asking for it on the conversion is a query error [live].
  - Your account has **no orders yet** in the last 90 days [live], so none of this has been seen with real sales.

### Product Feed [official, live]

`listItemFeeds` returned two catalogs dated 2026-12-02:

| Feed | FULL rows | DELTA rows |
|---|---|---|
| Shopee Brasil | 10,000 | 19,769 |
| Shopee Oficial BR | 100,000 | 174,456 |

- **Columns:**
  - `itemid`, `title`, `description`
  - `price` and `sale_price`, e.g. 39.90 → 19.90
  - `discount_percentage`, `item_rating`
  - `global_category1/2` with ids
  - `image_link`, `image_link_3`
  - `product_link`, and `product_short link` (a `universal-link` URL)
  - `global_item_attributes` (JSON)
- **Not in it:** commission and sales.
- The short link is **not** an affiliate link. It must be wrapped as in "Links" below.

## Limits and rules [official]

| Rule | Value |
|---|---|
| Rate limit | **8000 calls / hour** per app. Over it: code **10030**; wait for the next window |
| Clock | Timestamp within **10 minutes** of Shopee's, or 10020 "Request Expired" |
| Signature | `SHA256(AppId + Timestamp + Payload + Secret)`, lowercase hex (as `connectors/shopee.py` does) |
| Page size | 500 max for reports and feeds; offer lists default to 20 |
| Report paging | `scrollId` is single-use and lasts **30 s**. Two queries **without** a scrollId must be **more than 30 s apart** |
| Report history | **3 months**; more is an error |
| Sub-IDs | **5** per link; they come back joined with `-` in `utmContent`, so a value can't contain `-` |
| Batch links | 50 per `generateBatchShortLink` |
| Errors | 10000 system error (passing: retry; on 2026-12-03 Shopee refused about half of all searches this way, in 0.2 s, whatever the query, in streaks of up to ~13 s, so retries span ~31 s and failed searches run again at the end), 10010 bad query or field, 10020 auth or clock, 10030 rate limit, 10031-10035 access or account, 11000-11002 business or params |

## Each portal page, and whether it's worth it

| Portal page | Through the API? | Worth it? |
|---|---|---|
| **Shopee Offer**: categories "up to 5%" | `shopeeOfferV2` | **No.** 30 categories, all exactly 5% [live]. Nothing a product doesn't already say. |
| **Commissions XTRA**: shops "up to 18%" | `shopOfferV2` | **Low as a list** (see above). The useful part, products with seller commission, comes straight from `productOfferV2(isAMSOffer: true)`. |
| **Product Offer**: All / XTRA / Top Performing, "68% OFF", "Oficial" | `productOfferV2` with `listType 0`, `isAMSOffer`, `listType 2`; badges from `priceDiscountRate` and `shopType` | **High.** The best source of products. |
| **Exclusive Offers** (empty now) | No API; such sales show as `campaignType SELLER_TARGET_CAMPAIGN` | Not now. |
| **Custom Link** | `generateShortLink` / `generateBatchShortLink` (any Shopee URL) | Already used for products. Also allows shop and campaign posts. |
| **Affiliate Campaigns** (Cartinhas de Natal, Lovito…) | No API. Each is a landing page, e.g. `shopee.com.br/m/cartinhas-de-natal` | By hand only: a landing URL through Custom Link. |
| **Product Feed** | `listItemFeeds` + `getItemFeedData` | **Later**, for price history (below). |
| **Conversion Report** | `conversionReport` | Already used, but we drop the useful fields. |
| **Click Report** | No API | No. Our link-page clicks are our click data. |
| **Commission Bill / Payout Record** | `validatedReport` by an ID copied from the bill; payouts: no API | Low. |

Shopee's **native partnerships** with Instagram, Facebook, Pinterest and YouTube Shopping are outside the Open API; see [04](04-other-channels.md).

## What the hub does today, and what's wrong

| Area | Today | Problem |
|---|---|---|
| Discovery (`jobs/ingest.py`) | `productOfferV2(keyword, pages 1-3, limit 50)` per keyword; about 100 calls a day | Keyword relevance only. Top Performing and XTRA-by-sales go unused. |
| Fields (`connectors/shopee.py`) | 9 fields | `shopType`, `priceDiscountRate`, `periodEndTime`, `productCatIds`, `shopId`, `shopeeCommissionRate` and `priceMax` are never asked for. |
| **Score** (`ingest.offer_score`, `product_score`) | `commission_rate + extra_commission_rate` | **Double-counts [live].** An item at 13% total (3% + 10%) scores as 23%. The score caps commission at 15%, so this mostly lifts XTRA products in the 8-15% range above better ones. |
| **Produtos page** (`Products.tsx`) | "13%" and then "+10% extra" | The extra is **inside** the 13%. |
| Price freshness | Products older than 48 h expire at publish time | No re-check right before posting. A price change, or an XTRA offer ending inside those 48 h, goes out as is. |
| Links (`make_link`) | One `generateShortLink` per channel per post, at publish time | Each call can fail with 10000. Since 9ad0c7a a failure retries the draft, but it still delays the post. |
| Sub-IDs | 2 of 5: `[channel code, post number]` | Fine. The post number leads to everything else we know. |
| **Conversions** (`jobs/conversions.py`) | Re-reads orders bought in the last **30 days**; keeps the order total, commission, status and sub-ID | An order bought 35 days ago that completes on day 40 is never re-read, so it stays "pending". Item, buyer type, attribution, notes and click time are dropped. |
| Server `.env` keys | `SHOPEE_APP_ID` / `SHOPEE_APP_SECRET` | **Rejected (10020 Invalid Credential) [live].** Harmless while your account uses the keys saved in Ajustes. If those are removed, the owner's fallback fails. Update or delete them. |

## What to build, ranked

Effort: **S** = hours, **M** = a day or two, **L** = several days.

### 1. Score with the real commission (S, high value, a bug fix)
- Score on `commissionRate` alone. Also fetch `shopeeCommissionRate`.
- Show "13% (10% extra da loja)" on Produtos.
- Stored products are re-scored on the next search.

### 2. Better discovery (M, high value)
Add these sources to the keyword search, scored the same way:
- **Top Performing** (`listType: 2`, 2-3 pages):
  - proven sellers with good commission [live];
  - mixed categories, so keep only those whose level-1 category (`productCatIds[0]`) matches a niche's.
- **Per keyword, XTRA by sales** (`keyword + isAMSOffer: true + sortType: 2`): popular items with seller money behind them [live].
- **Not** `sortType: 5` alone: the top of that list is items with no sales [live].
- **Floors for every source:** rating ≥ 4.5, sales above a minimum, and a rating present (not "0").
- **Learn niche categories** from what's already saved (`productCatIds`). Later, `listType: 4` with a category id finds products whose titles miss our keywords.
- Keep "save only ~2× drafts per day", so Firestore writes stay low.

### 3. Re-check the offer just before it posts (S-M, high value)
- One `productOfferV2(itemId)` call per draft at publish time.
- **If the item is gone or its commission fell a lot,** skip it as "expired".
- **If the price changed,** use the new price in the text.
- This replaces "older than 48 h" with a live check, and stops a post from promising R$ 39,90 when Shopee shows R$ 49,90.

### 4. Use the fields we already get (S, medium-high value)
- **`priceDiscountRate`:** "-68%" is the strongest hook in BR deal posts. Give it to the LLM and templates.
- **`shopType`:** "Loja Oficial" or "Indicado" as a trust line, and a score bonus.
- **`periodEndTime`:** when it isn't the year-3000 placeholder, "comissão extra até DD/MM"; scheduling can favour offers that end soon.
- **`productCatIds`:** match products to niches automatically, and pick the video's music mood.

### 5. Links that don't fail (S-M, medium value)
**Option A, local links [official]:**
- `https://s.shopee.com.br/an_redir?origin_link=<urlencoded product URL>&affiliate_id=<id>&sub_id=tg-123`
- **Pros:** no network call.
- **Getting the affiliate id:** it's in the long link that `generateBatchShortLink` returns [live], so the hub can learn and save it once per person.

**Option B, batch:** one `generateBatchShortLink` for all of a draft's channels.

**Recommendation:**
- Keep the short link: it opens the Shopee app faster.
- Make links in **one batch call**.
- **Fall back to the local link** if Shopee fails. Posts go out on time, and tracking is the same.

### 6. Richer conversions (M, high long-term value)
- Re-read **90 days**, not 30.
- Store per item: `itemId`, `qty`, `actualAmount`, `displayItemStatus`, `itemNotes`, `fraudReason`, `attributionType`, `campaignType`, `completeTime`.
- Store per conversion: `buyerType`, `clickTime`, `netCommission`.
- **What that answers:**
  - Did the buyer take the product we posted, or something else in the same or another shop?
  - New or returning buyer? Shopee pays more for new ones.
  - Why was an order cancelled?
  - How long from click to purchase?
- **Later (L):** feed what actually converted, by category, shop, price band and discount, back into the score.
- Can't be tested with real sales until orders arrive.

### 7. Price history from the Product Feed (L, medium value, later)
- Load the FULL files once, then the DELTA files daily:
  - about 110k rows at first, 500 per call;
  - then about 200k changed rows a day: 400 calls a day, well within 8000/h.
- Keep a daily price for **only** the items we've saved or posted, not the whole catalog, so Firestore stays small.
- **What it enables:** "menor preço em 30 dias", and catching fake "de/por" discounts.
- **Limits:**
  - commission still comes from `productOfferV2`;
  - the feed covers only these two curated catalogs, not all of Shopee.

### 8. Sub-ID for the link page (S, low-medium value)
- A third sub-ID such as `bio` would separate link-page sales from channel-post sales. They share one link today.
- Only if the link page gets its own links.

### Not worth building
- **Shopee Offer** categories: a flat 5%.
- **The XTRA shop lists**, as a source by themselves.
- **`validatedReport`:** needs a manual ID.
- **Exclusive Offers, Affiliate Campaigns, Click Report:** no API.
- **The v1 queries:** deprecated.
- **The partner operations:** for networks, not affiliates.
- **The new/existing-buyer rate fields:** being removed.

## Still open
- **Conversion fields with real sales:** the account has no orders yet. Recheck once the first sales arrive.
- **Top Performing per category [live, 2026-12-03]:** 21 of the 25 products it returned fall in the five default
  categories (Casa e Decoração, Beleza, Pets, Mãe e Bebê, Esportes).
- **Listing a category [live, 2026-12-03]:**
  - `productCatId:<L1>, sortType:2, isAMSOffer:true` works: best-selling products with seller commission
    (e.g. 70k-sold items in Casa e Decoração).
  - The same **without `isAMSOffer`** doesn't always fail, as first noted, but it fails with 10000 about 4 times as
    often: page 1 answered 7 of 36 times against 19 of 36 with the filter, across 6 categories [live, 2026-12-03].
  - Keep the filter on whole categories: it loses almost nothing. Unfiltered best sellers sell 20–40% more but pay
    less (average commission 7–11% against 11–16%), so only 2 of the 60 best-scored products (10 per category)
    came only from the unfiltered list, and the best score was the same or higher with the filter.
  - `productCatId:<L2>, sortType:2` works without `isAMSOffer`.
  - `listType:3, matchId:<L1>` lists the category in Shopee's own order; `listType:4` returns nothing.
- **Feed categories [live]:** `global_catid1/2` are the same ids as `productCatIds[0]/[1]`; the names
  (`global_category1/2`) are in English, e.g. "Home & Living" / "Bathrooms".
- **`sales`: lifetime or recent?** Still unknown: the API doesn't say, and checking needs the product pages.
