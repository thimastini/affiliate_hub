---
title: Automation and APIs
description: The affiliate and social-platform APIs available from Brazil, their access rules and limits, what may be automated, and a proposed build order for this repo's pipeline.
tags: [automation, api, shopee-open-api, pinterest-api, instagram-graph-api, tiktok-api, youtube-api, telegram, whatsapp, architecture]
last_verified: 2026-12-01
confidence: medium-low
sources:
  - research_notes/Faceless affiliate marketing Brazil/automation_apis.md
  - https://github.com/gregojoao/shopee-affiliate
  - https://apify.com/viralanalyzer/shopee-affiliate-products
  - https://developers.mercadolivre.com.br/
  - https://www.mercadolivre.com.br/l/afiliados-gerar-link
  - https://affiliate-program.amazon.com/creatorsapi/docs/en-us/paapiv5-deprecation
  - https://developers.pinterest.com/docs/reference/ratelimits/
  - https://developers.pinterest.com/docs/key-concepts/access-tiers/
  - https://developers.facebook.com/docs/instagram-platform/content-publishing/
  - https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-user/content_publishing_limit
  - https://developers.tiktok.com/doc/content-posting-api-reference-direct-post
  - https://developers.google.com/youtube/v3/determine_quota_cost
  - https://developers.google.com/youtube/v3/docs/videos/insert
  - https://core.telegram.org/bots/faq
  - https://developers.facebook.com/docs/whatsapp/cloud-api/overview
---

# Automation and APIs

## What can and can't be automated

| Step | Automate? | How |
|---|---|---|
| Product discovery and scoring | **Yes** | Shopee Affiliate Open API (official). Mercado Livre public API for data. |
| Affiliate link creation | **Shopee: yes** (API short links with sub-IDs). **Mercado Livre: no** (manual portal). **Amazon:** tag-based. | Never rewrite or cloak links yourself. |
| Captions and image/pin rendering | **Yes**, with a human review gate | Templates + an LLM for PT-BR copy, with the disclosure line always included |
| Video | **Partly** | You film; assembly (cuts, captions, music) can be scripted. Fully AI-made videos run into originality rules ([05](05-content-and-niches.md)). |
| Publishing | **Platform-dependent** (table below) | Official APIs or approved schedulers only |
| **Native Shopee product tagging** (Pinterest, IG, FB, YouTube) | **Unknown, probably in-app only** | The biggest open question. Test it before designing around it. |
| Conversion tracking | **Yes** | Shopee `conversionReport` by sub-ID |
| WhatsApp groups and blasts | **No** (ban and LGPD risk) | Only Cloud API templates to opted-in users. Channels are posted by hand. |

## Affiliate APIs

### Shopee Affiliate Open API (Brazil)
> **Checked against the official doc and live calls on 2026-12-03: see [17-shopee-open-api.md](17-shopee-open-api.md)** for the full operation list, limits and what to build. The lines below are kept as first researched.

- **Endpoint:** `https://open-api.affiliate.shopee.com.br/graphql` (GraphQL over HTTPS) [official].
- **Access:** after you're approved as an affiliate, get an **App ID + Secret** in the dashboard's Open API section. Some markets require a separate application.
- **Auth:** a signed `Authorization` header. It's a plain SHA-256 over `AppId + Timestamp + Payload + Secret` (not HMAC), with the timestamp within 10 minutes of Shopee's clock [official].
- **Queries** (the full list of 9 is in [17](17-shopee-open-api.md)) [official]:
  - `productOfferV2`: search products with commission rate, price, sales, rating, image and offer link. Pages of up to about 500.
  - `shopOfferV2` / `shopeeOfferV2`: shop and campaign offers
  - `generateShortLink`: affiliate short link from a product URL, with **`subIds`** for per-post tracking
  - `conversionReport`: orders and commission by sub-ID
- **Rate limit:** **8000 calls/hour** per app; over it, error code `10030` [official].
- **Rule:** the API is the sanctioned path. **Don't scrape** Shopee pages.

### Mercado Livre
- **No affiliate link API.** Links are made in the affiliate portal (labels allowed). Home, offers, search and category pages can't be linked [official].
- **Public data API:** `GET https://api.mercadolibre.com/sites/MLB/search?q=...` and `GET /items?ids=...`. Rate limits unverified.

### Amazon (Brazil)
- **PA-API 5.0 is deprecated** in favor of the **Creators API** (OAuth 2.0; old keys don't work) [official]. Third parties date the shutdown to Apr/May 2026. **Brazil support and eligibility (qualifying sales) are unconfirmed.**

### AliExpress, Awin, Lomadee, Rakuten
Not researched. They all have affiliate APIs or feeds of some kind. Check when you add them.

## Social platform APIs

| Platform | Access | Key limits | Catch | Status |
|---|---|---|---|---|
| **Pinterest API v5** | App + OAuth. **Trial** → **Standard** after review, including a **screen-recorded OAuth demo** | Trial **~1,000 req/day**. Standard ~100 req/s per user. | **Trial pins are private/sandbox.** Public posting needs Standard. Spam rules apply to automated pinning. | primary snippet + secondary |
| **Instagram Graph API** | Business/Creator account linked to a FB Page | **50 published containers / 24 h** per account (check `content_publishing_limit`). Another Meta page says 100. | Feed, Reels, carousels, Stories via containers. **Shopee affiliate tags via API unknown.** | primary |
| **TikTok Content Posting API** | App review + **audit** | Direct Post init **6 req/min** per user token | **Unaudited apps can only post private.** Daily caps exist (`spam_risk_too_many_posts`). | primary |
| **YouTube Data API v3** | Google Cloud project | **10,000 units/day**; `videos.insert` **100 units** (older docs said 1,600) | **Unverified projects upload as private** until a compliance audit | primary |
| **Telegram Bot API** | Bot = admin of your channel | ~1 msg/s per chat, **20 msg/min per group**, ~30 msg/s broadcast | Easiest fully automated channel | primary |
| **WhatsApp Cloud API** | Meta Business + verified number | 80 msg/s default; 1 msg per 6 s per user; templates outside the 24 h window | Template-only, opt-in required. The Groups capability is small-scale. **No Channels API found.** | primary |

**Schedulers** (an alternative to doing every app review yourself): **Tailwind** (Pinterest-first), **Metricool** (popular in Brazil; Pinterest, IG, TikTok, YouTube), **Publer** (includes Telegram), **Buffer**. They already hold the platform approvals. Prices not verified.

## Tracking design

- **One sub-ID per post** (e.g. `pin_2027w03_organizador01`). Shopee allows **5 sub-ID slots**, returned joined with `-` [official]. The hub uses `[channel code, post number]`.
- Join Shopee's `conversionReport` → `posts` table → commission per post, channel, product and template.
- **Don't** put your own redirect domain in front of links on **Pinterest** (redirects and shorteners get flagged) or for **Amazon** (cloaking restrictions). A redirect domain is fine on your own site and Telegram, as long as the program's terms allow it [confirm per program].
- Native integrations may not carry your sub-IDs, so you'd attribute them from the platform's own report. Unknown until tested.

## Proposed build order for this repo

Ship value in the order that needs the fewest approvals:

1. **`ingest`**: Shopee Open API client (sign, query `productOfferV2`, store a snapshot). Plus a scorer: `sales × rating × commission × price-band fit`. Output: a daily ranked shortlist per niche.
2. **`links`**: `generateShortLink` with sub-IDs, stored per (product, post).
3. **`publish/telegram`**: auto-post "achadinhos do dia" to your channel (image + price with date + link + disclosure). It's the first fully automated channel because it needs no review.
4. **`render/pins`**: 1000×1500 pin images from HTML templates or Canva bulk-create CSV, with PT-BR titles and descriptions. You publish them manually or through a scheduler at first.
5. **`track`**: nightly `conversionReport` import → per-post performance table → feed the winners back into the scorer.
6. **`publish/pinterest`**: Pinterest API once **Standard access** is approved (apply early, since review takes time).
7. **Video**: scripted assembly of *your* clips (cuts, captions, TTS where you choose), posted through a scheduler or the official APIs after their audits.

**Data model sketch:** `programs`, `products` (source, external_id, title, price, rating, sales, image_url), `offers` (product_id, commission_rate, extra_commission, seen_at), `posts` (platform, external_post_id, product_id, sub_id, published_at, template), `conversions` (sub_id, order_value, commission, status, date).

**Guardrails to build in from day one:**
- The disclosure line is **injected by code**. No caption can be published without it.
- Price text always carries a date.
- **Human approval** before anything goes public.
- Per-platform rate limiters, and a log of every 4xx/429 response.
- No scraping, no unofficial WhatsApp libraries, and no posting identical media twice to the same platform.

## Open questions (resolve by testing or reading official docs)

1. ~~The official Shopee Open API doc: signature format, `generateShortLink` and sub-ID syntax, rate limits~~: answered in [17](17-shopee-open-api.md). The automation terms are still open.
2. Can **native Shopee product tags** be applied through the Pinterest, IG, FB or YouTube APIs, or only in-app?
3. Pinterest Standard-access review criteria and timeline. Does Pinterest's CSV bulk upload still exist for business accounts?
4. Instagram publishing limit: 50 or 100 per 24 h.
5. Amazon Creators API Brazil support.
6. Mercado Livre API rate limits and terms on programmatic use of item data in ads.
