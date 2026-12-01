# Automation APIs for a Brazil-based faceless affiliate pipeline

As-of date for all claims: 2026-12-01 (retrieval date). Each claim carries its source URL and the status of that source. "UNVERIFIED" means no primary source was found in this pass.

Method note: about 17 search and fetch calls. Primary pages were fetched where they loaded (Amazon deprecation page, Instagram content_publishing_limit, TikTok Direct Post, Telegram FAQ, WhatsApp Cloud API overview, YouTube quota page). Pinterest's create-app page returned 404, and several Shopee and Pinterest details come only from search snippets or third-party sites. Those are labelled.

---

## 1. Shopee Affiliate Open API (Brazil)

**Availability and access.** Brazil endpoint: `open-api.affiliate.shopee.com.br/graphql`. Apply at affiliate.shopee.com.br. After approval, App ID and App Secret are read from the Open API section of the affiliate dashboard. Sources: [Apify actor "Shopee Affiliate Products Finder"](https://apify.com/viralanalyzer/shopee-affiliate-products) (secondary); [third-party .NET SDK listing](https://packagist.org/packages/syscage/sdk-shopee-php) (secondary, PHP SDK, not the affiliate .NET SDK; treat as an unverified lead). Official Shopee developer docs were not found in this pass.

**Auth.** Requests are GraphQL over HTTPS and signed with HMAC-SHA256 using AppID and Secret. The exact signature construction (string to hash, field order, header name, timestamp rules) is UNVERIFIED. Check Shopee's own affiliate Open API doc before coding. Do not reuse the seller Open Platform signing code: [go-shopee](https://pkg.go.dev/github.com/ultramcu/go-shopee) targets the seller platform, not the affiliate API (secondary, stated by its own description in search results).

**Queries named in third-party tooling** (secondary, UNVERIFIED against official schema):
- `productOfferV2`: product offers. Pagination limit reported as 500 per page.
- `shopOfferV2`: shop offers.
- `shopeeOfferV2`: campaigns.
- `conversionReport`: conversion/commission data.
- Short-link generation: not confirmed in this pass (UNVERIFIED).
- Commission field: decimal string (0.38 = 38%), per the Apify FAQ (secondary).

**Rate limits.** UNVERIFIED. No source found.

**Terms restrictions.** UNVERIFIED. Read the affiliate program terms on affiliate.shopee.com.br before automating scraped-like pulls; the API is the sanctioned path, scraping is not.

---

## 2. Mercado Livre

**Affiliate link generation.** No public API found for creating affiliate links. Links are made manually in the affiliate portal ("Central de Afiliados", share action, or the link generator tool) and can carry labels for tracking. Sources: [Mercado Livre affiliate program (BR)](https://mercadolivre.com.br/l/afiliados-home) (primary, page date not visible); [Gerar link help page](https://www.mercadolivre.com.br/l/afiliados-gerar-link) (primary). Pages such as home, daily deals, offers and search results cannot be linked.

**Eligibility.** Regular affiliates need approval; creator tier requires more than 10,000 followers on TikTok or Instagram plus approval. Source: search snippet of Mercado Livre help pages (primary, but eligibility thresholds UNVERIFIED on the live page).

**Public search and item data.** Documented under the Brazil developer portal at developers.mercadolivre.com.br (items-and-searches page, primary, dates 2024-2026 vary across country sites):
- `GET https://api.mercadolibre.com/sites/MLB/search?q=...` (keyword search, `limit` and `offset` paging). Site-level search filter reportedly only for MLM, MLC and MLB, conflicting with other pages (UNVERIFIED).
- `GET /items?ids=...` (item details, comma-separated IDs).
- `GET /users/{user_id}/items/search` (seller items; some pages require a Bearer token; `search_type=scan` for over 1000 items).
- Rate limits: UNVERIFIED. Confirm on the developers portal.

**Rules.** Using search results to feed content is allowed by the public API terms, but affiliate links must be generated in the portal, not by URL rewriting. UNVERIFIED that this restriction is stated in the terms; confirm.

---

## 3. Amazon: PA-API 5.0 and Creators API

**Status.** PA-API 5.0 is deprecated and replaced by the **Creators API**. Source: [PA-API 5 deprecation page](https://affiliate-program.amazon.com/creatorsapi/docs/en-us/paapiv5-deprecation) (primary; fetched). The page states deprecation but gives **no date** in the fetched text. Calls to PA-API 5 return HTTP 403 `AccessDeniedException` in the fetched page's context.

**Conflicting dates.** Third-party sources give April 30, 2026 as the recommended migration cutoff and May 15, 2026 as the endpoint retirement date ([DEV Community post](https://dev.to/th3nate/amazon-pa-api-v5-is-shutting-down-april-30-2026-here-is-what-changes-at-the-auth-layer-22ek), secondary). Treat both as UNVERIFIED until checked in Amazon's own page. As of 2026-12-01 both dates are past, so PA-API 5 should be assumed dead.

**Auth change.** Creators API uses OAuth 2.0 instead of AWS Signature v4. Existing PA-API access key and secret do not work; new credentials must be generated after registering for Creators API. Source: [Migrating to Creators API](https://affiliate-program.amazon.com/creatorsapi/docs/en-us/migrating-to-creatorsapi-from-paapi) (primary, cited via search; the page's own text not fetched).

**Eligibility and Brazil support.** Not confirmed. Brazil appears only as a country flag on the Creators API docs (primary, fetched). Whether Amazon.com.br is supported via Creators API, and the qualifying-sales requirement, are UNVERIFIED. Amazon Brasil affiliate program status must be confirmed on affiliate-program.amazon.com.br.

**Automation rule.** Amazon Associates allows API use for product data display, but the docs and program terms require the associate's own link tags and disclosure. Exact wording UNVERIFIED in this pass.

---

## 4. AliExpress, Awin, Lomadee, Rakuten

**Not researched in this pass.** Status: UNVERIFIED for all four. The Lomadee and Awin networks are the likely Brazilian aggregators; their current API docs were not fetched. Treat as open questions.

---

## 5. Pinterest API v5

**Registration and access tiers.** Access tiers page: [developers.pinterest.com access tiers](https://developers.pinterest.com/docs/key-concepts/access-tiers/) (primary, found by search, not fetched). Create-app page at `developers.pinterest.com/docs/getting-started/create-app/` returned 404 in this pass.

**Trial vs Standard.** Trial: 1,000 requests per day per app. Standard: 100 requests per second per user per app. Source: [Pinterest rate limits](https://developers.pinterest.com/docs/reference/ratelimits/) (primary, from search snippet; the table was truncated). Trial-created pins are private sandbox pins; public posting requires Standard (secondary, third-party guides).

**Upgrade.** Standard access needs a review with a video-recorded OAuth flow, including solo developers. Approval criteria are not published as a fixed checklist (secondary, third-party guides; UNVERIFIED on Pinterest's own page). Forum reports show Trial apps stuck in review and 401 "consumer type is not supported" errors (secondary, [Pinterest community](https://community.pinterest.biz/t/update-developer-app-approvals/45527?page=10)).

**Creating pins and boards, video upload.** The v5 endpoints for pin and board creation exist; the video upload flow (register media, upload, poll status, then create pin) is UNVERIFIED in this pass.

**Automated posting and spam rules.** UNVERIFIED. Developer guidelines were not fetched. Assume Pinterest restricts spammy repeated pins and that duplicate-link automation is risky.

---

## 6. TikTok Content Posting API

**Endpoints.** Direct Post: `POST /v2/post/publish/video/init/` (scope `video.publish`). Video source is either `PULL_FROM_URL` or `FILE_UPLOAD`. Source: [Direct Post reference](https://developers.tiktok.com/doc/content-posting-api-reference-direct-post) (primary, fetched, date not shown). The upload-to-inbox/draft flow was not described on the fetched page (UNVERIFIED for the exact endpoint).

**Audit and visibility.** Content from unaudited clients is restricted to private viewing mode. Error `unaudited_client_can_only_post_to_private_accounts` (403). Source: same Direct Post reference (primary, fetched). Unaudited clients may allow up to 5 users to post in a 24-hour window, and all those accounts must be private at posting time (secondary, third-party guide; UNVERIFIED on TikTok's page). Audit lifts visibility restriction after ToS compliance review; [Content Sharing Guidelines](https://developers.tiktok.com/docs/en/content-sharing-guidelines) (primary, found by search, not fetched).

**Rate limits.** Each user access token: 6 requests per minute on init. HTTP 429 `rate_limit_exceeded`. Daily caps: error codes `spam_risk_too_many_posts` and `reached_active_user_cap` (primary, fetched; numeric values not given).

**Video constraints.** Formats: `video/mp4`, `video/quicktime`, `video/webm`. Upload URL valid one hour. Chunked upload supported. Max size not on the fetched page (UNVERIFIED; see media transfer guide).

---

## 7. Instagram Graph API (content publishing)

**Formats.** Feed, Reels, Stories and carousels are supported through container creation then publish. Carousels: one publish, but whether each child container counts toward quota is UNVERIFIED. Source: [Content Publishing guide](https://developers.facebook.com/docs/instagram-platform/content-publishing/) (primary, found by search).

**24-hour limit.** The fetched [content_publishing_limit reference](https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-user/content_publishing_limit) says the quota is **currently 50** IG containers per 24 hours (`quota_duration` 86400). The `since` parameter defines the window (up to 24 hours back). Search results also cite 100 on another Meta page, and 25 was the 2021 launch figure. Treat **50 as the current value** with a note that 100 conflicts (secondary). Check `GET /<IG_ID>/content_publishing_limit` for each account.

**Account requirements.** Professional (Business or Creator) account linked to a Facebook Page, as commonly required. UNVERIFIED in this pass; confirm on the Content Publishing page.

---

## 8. Facebook Pages API

**Not researched in this pass.** UNVERIFIED for limits and page-post rules. The Instagram and Pages content flows are commonly linked through Meta's developer platform; check developers.facebook.com.

---

## 9. YouTube Data API v3

**Quota.** Default 10,000 units per day for most methods. `videos.insert` costs **100 units** per call on the default daily allocation of the quota page. Source: [YouTube quota cost page](https://developers.google.com/youtube/v3/determine_quota_cost) (primary, fetched). Conflicting third-party claims of 1,600 units per upload are UNVERIFIED; check Cloud Console.

**Unverified projects.** Videos uploaded via `videos.insert` from unverified API projects created after 28 July 2020 are restricted to private viewing mode until the project passes an audit. Source: [Videos: insert](https://developers.google.com/youtube/v3/docs/videos/insert) (primary, found by search; Google's audit guide is [quota and compliance audits](https://developers.google.com/youtube/v3/guides/quota_and_compliance_audits)). Restriction applies per Cloud project, not per channel. Audit request uses the same form as quota increases.

---

## 10. Telegram Bot API

Source: [Telegram Bot FAQ](https://core.telegram.org/bots/faq) (primary, fetched).
- Single chat: no more than 1 message per second. Sustained overages give 429.
- Group: 20 messages per minute.
- Broadcast: about 30 messages per second without paid broadcasts. Paid broadcasts raise this to 1000 per second at 0.1 Stars per extra message, and require 100,000 Stars balance and 100,000 monthly active users.
- Channels: a bot can post to a channel it is an admin of. The FAQ gives no posting rate limit for channels (UNVERIFIED for a specific channel limit).

---

## 11. WhatsApp Business Cloud API

Source: [Cloud API overview](https://developers.facebook.com/docs/whatsapp/cloud-api/overview) (primary, fetched).
- Groups: the Cloud API lists "create, manage, and message WhatsApp group conversations" as a capability. Channels: not mentioned on the page (UNVERIFIED).
- Throughput: business phone numbers send up to 80 messages per second by default.
- Business-initiated messages outside the customer service window: template messages only, which need prior approval and user opt-in that names the business and intent.
- Pair rate: 1 message per 6 seconds to the same user; burst up to 45 messages in 6 seconds.
- Messaging limits are unique users per 24 hours per portfolio; tier upgrades depend on template quality.

**Unofficial libraries** (such as WhatsApp Web wrappers): not researched in this pass. Ban risk is generally treated as high by the vendor's terms; UNVERIFIED with a primary source.

---

## 12. Scheduling tools (Buffer, Metricool, Publer)

Source: vendor pages and comparison blogs (secondary, all vendor-written). Prices as of 2026 are UNVERIFIED.
- **Metricool**: supports Pinterest, TikTok, Instagram and YouTube. Pricing by "brands" with X at a paid add-on. Free tier channel count conflicts between sources.
- **Publer**: supports Instagram, TikTok, Pinterest, YouTube and Telegram. Price not confirmed.
- **Buffer**: supports Pinterest and TikTok. YouTube support appears limited to Shorts. Essentials about $6 per channel per month per Buffer's page; $5 per channel per Dupple (conflicting).

Verify exact prices on each vendor's pricing page before buying.

---

## 13. Link management and tracking

**Sub-IDs and labels.** Amazon uses `tag` (Associates ID). Mercado Livre uses labels in the portal. Shopee provides sub_id parameters in its affiliate link output; exact parameter names are UNVERIFIED. AliExpress, Awin and Lomadee: UNVERIFIED.

**Own-domain redirect.** Using a branded redirect on your own domain is generally permitted if the affiliate link is not cloaked in a way the program forbids. Each program has its own rule; UNVERIFIED per program. Amazon Associates specifically restricts link cloaking and URL shorteners for its links (UNVERIFIED, confirm in the Associates operating agreement).

**Per-post conversion pull.** Shopee `conversionReport` (secondary, see Section 1). Mercado Livre and Amazon: UNVERIFIED reporting API for this pass.

---

## Limits table

| Platform | Item | Limit | Source | Status |
|---|---|---|---|---|
| Pinterest | Trial requests | 1,000 per day per app | [rate limits](https://developers.pinterest.com/docs/reference/ratelimits/) | primary, truncated snippet |
| Pinterest | Standard requests | 100 per second per user per app | same | primary, truncated snippet |
| TikTok | Direct Post init | 6 requests per minute per user token | [Direct Post](https://developers.tiktok.com/doc/content-posting-api-reference-direct-post) | primary, fetched |
| TikTok | Unaudited posting | Private only; up to 5 users per 24h | Direct Post (private rule); cap secondary | private rule primary; cap UNVERIFIED |
| Instagram | Content publishing | 50 containers per 24h (current); 100 on conflicting Meta page | [content_publishing_limit](https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-user/content_publishing_limit) | primary, fetched |
| YouTube | Daily quota | 10,000 units per day | [quota page](https://developers.google.com/youtube/v3/determine_quota_cost) | primary, fetched |
| YouTube | videos.insert | 100 units per call | same | primary, fetched |
| YouTube | Unverified project | Uploads forced private until audit | [videos.insert](https://developers.google.com/youtube/v3/docs/videos/insert) | primary, via search |
| Telegram | Single chat | 1 message per second | [FAQ](https://core.telegram.org/bots/faq) | primary, fetched |
| Telegram | Group | 20 messages per minute | same | primary, fetched |
| Telegram | Broadcast | about 30 per second (free) | same | primary, fetched |
| WhatsApp | Throughput | 80 messages per second default | [Cloud API overview](https://developers.facebook.com/docs/whatsapp/cloud-api/overview) | primary, fetched |
| WhatsApp | Same user | 1 per 6 seconds | same | primary, fetched |
| Shopee | Page size | 500 | Apify actor (secondary) | secondary |
| Shopee | Rate limit | UNVERIFIED | n/a | UNVERIFIED |
| Mercado Livre | Public API rate limit | UNVERIFIED | n/a | UNVERIFIED |
| Amazon | PA-API 5 | deprecated; Creators API replaces it | [deprecation page](https://affiliate-program.amazon.com/creatorsapi/docs/en-us/paapiv5-deprecation) | primary, no date |

---

## Suggested pipeline architecture

Stays within the rules above by using official APIs for data and posting, and manual steps where the platform requires them.

1. **Discovery.** Shopee `productOfferV2` and `conversionReport` through the affiliate Open API (signed requests, cache results). Mercado Livre public search and `/items` for data only. Amazon Creators API (OAuth) once Brazil eligibility is confirmed. Store product data with source, commission, and the affiliate link.
2. **Link generation.** Shopee short links from the API if confirmed. Mercado Livre links made manually in the portal (or per-item in a human step). Amazon tags applied by the Associates tag. Do not cloak or rewrite affiliate links.
3. **Content generation.** Generate copy and images in-house. Human review before publish. Keep disclosure text on every post.
4. **Scheduling.** Use an official scheduler (Metricool or Publer) or the platform's own APIs: TikTok Direct Post (private until audited), Instagram content publishing (respect the 50-per-24h limit via `content_publishing_limit`), YouTube `videos.insert` (private until audited), Pinterest Standard tier. Telegram channel posts through the Bot API. WhatsApp only via approved templates to opted-in users, not group spam.
5. **Tracking.** Per-post sub_id or UTM parameters on each link; map posts to conversions via Shopee `conversionReport` and each portal's report. Store results in one table keyed by post ID and sub_id.
6. **Ops.** One Cloud project per platform for quota isolation. Log all 429 and 403 responses. Human approval gate before any public publish on unaudited apps.

Key compliance points: do not scrape Shopee or Mercado Livre pages; do not publish unaudited TikTok or YouTube content to public; do not use unofficial WhatsApp libraries; do not automate link creation outside the program's own tools.

---

## Open questions / UNVERIFIED

1. Shopee: exact signature algorithm, official doc URL, short-link API existence, rate limits, and affiliate terms on automation.
2. Amazon: exact PA-API 5 shutdown date (sources conflict: April 30 vs May 15, 2026, both past), Creators API Brazil support, qualifying-sales rule for Amazon Brasil.
3. Instagram: 50 vs 100 per 24h; whether carousel children count toward quota; account requirements.
4. TikTok: upload-to-inbox endpoint details, numeric daily cap for unaudited clients, audit timeline.
5. Pinterest: create-app page returned 404; need current Trial/Standard rate table and the review checklist; spam rules unverified.
6. YouTube: whether 1,600-unit upload cost claim is true (conflicting); Google's own text on private-by-default for unverified projects was cited via search, not fetched in full.
7. Telegram: any posting limit for channels.
8. WhatsApp: Channels API support; unofficial library ban risk not checked against a primary source.
9. Mercado Livre: rate limits and whether terms forbid programmatic link rewriting.
10. Facebook Pages API, AliExpress, Awin, Lomadee, Rakuten: not researched.
11. Scheduler prices for 2026: vendor pages not fetched; all figures are from comparison blogs.
12. Own-domain redirect and shortener rules per program: not verified.
