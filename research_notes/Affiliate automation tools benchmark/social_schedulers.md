# Social media scheduling tools used by affiliate creators in Brazil (benchmark, as of Dec 2026)

Scope: which tools publish to Telegram, Pinterest, Instagram, Facebook, Threads, TikTok and YouTube Shorts, and what they cost. Our app publishes approved affiliate posts to those seven channels.

Reliability note: most prices below come from third-party aggregators or from pages whose dates are unknown. Official pages were fetched where they worked; where they did not, that is stated. Verify prices on the vendor page before any decision. Currencies are kept as published (BRL for mLabs/Postgrain; USD for the rest).

## Headline comparison for our seven channels

| Tool | Telegram | Pinterest | Instagram (Feed/Reels) | Facebook | Threads | TikTok | YouTube Shorts | Start price (per source) |
|---|---|---|---|---|---|---|---|---|
| mLabs (BR) | Not listed | Yes | Yes (feed, carousel, Stories, Reels) | Yes | Yes | Yes (video) | Yes | R$29,90/mo per brand (blog, Jul 2025) |
| Etus (BR) | Not listed | Yes (per B2B Stack) | Yes | Yes | Not listed | Not listed | Not listed | R$8/mo (B2B Stack, unverified) |
| Postgrain (BR) | No | No | Yes only | No | No | No | No | R$29,99/mo (Capterra/GetApp) |
| Buffer | No | Yes | Yes (business/creator) | Yes (Pages) | Yes | Yes (business profiles) | Yes (Shorts) | US$6/channel/mo (Essentials, monthly) |
| Later | No | Yes | Yes | Yes | Yes | Yes | Yes | US$25/mo Starter (monthly billing) |
| Metricool | Not listed | Yes | Yes | Yes | Yes | Yes | Yes | from US$20-25/mo (see note) |
| Hootsuite | Not stated | Not stated | Not stated in fetched page | Not stated | Not stated | Not stated | Not stated | US$99/user/mo (Standard, annual) |
| Publer | Not checked (fetch failed) | | | | | | | Not retrieved |

No tool reviewed lists Telegram publishing. WhatsApp appears only in mLabs' integrations list (see mLabs). Telegram is therefore a gap in every commercial tool we looked at, which supports keeping Telegram in our own app.

## Platform constraints that apply to any tool (and to us)

### Instagram API publishing cap
- Meta's current Content Publishing page says a limit of 100 API-published posts in a rolling 24-hour period; carousels count as one post; reels use the same container flow. Source: [Meta Content Publishing](https://developers.facebook.com/docs/instagram-platform/content-publishing/). Current usage can be read from [IG User Content Publishing Limit](https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-user/content_publishing_limit) (quota_duration 86400 s).
- Conflict: several third-party tools and some older Meta doc versions cite 50 per 24 h (Metricool, Ayrshare cited in search snippets). Treat 100 as the documented figure but read the usage endpoint at runtime instead of hard-coding either number. Source for the conflict: [bundle.social analysis](https://bundle.social/blog/instagram-api-rate-limits).

### TikTok Content Posting API (unaudited clients)
- Unaudited clients can post only to private accounts; the publish call is blocked for public visibility. Source: [TikTok Direct Post reference](https://developers.tiktok.com/docs/en/content-posting-api-reference-direct-post).
- An audit removes the private-only restriction; the docs say the client "must undergo an audit" after testing. Source: [TikTok Direct Post overview](https://developers.tiktok.com/docs/en/content-posting-api-get-started) and [Content Sharing Guidelines](https://developers.tiktok.com/docs/en/content-sharing-guidelines).
- Third-party blog reports: 5 users per 24 h cap for unaudited clients, and HTTP 403 with code `unaudited_client_can_only_post_to_private_accounts`. Source: [adaptlypost](https://adaptlypost.com/blog/why-does-my-app-need-approval-post-tiktok) (not verified against TikTok docs). No timeline for the audit is published.
- Implication for us: until audited, TikTok posts from our app would be private. Check whether our TikTok app has the audit.

## Per-tool entries

### mLabs (Brazilian, Brazilian Portuguese)
- **Networks (per official integrations page):** Facebook (videos, Reels, images, albums); Instagram (feed, carousel, Stories, Reels with cover and mentions); LinkedIn; X (needs monthly credit package); YouTube incl. Shorts; TikTok (video with cover); Pinterest (pins); Threads (posts, polls, reposts); Canva as a design integration. Source: [mLabs integrações](https://www.mlabs.com.br/integracoes).
- **Telegram:** not mentioned. **WhatsApp:** appears in the integrations list of a 25 Jul 2025 blog article, with no publishing detail. Source: [mLabs planos blog](https://www.mlabs.com.br/blog/mlabs-planos/).
- **AI:** caption creation with hashtag suggestions; best-time suggestions per network; competitor and market analysis (exclusive tier). Source: [mLabs planos](https://mlabs.com.br/planos). Repurposing and video generation are not mentioned.
- **Approval/team:** post approval by email and WhatsApp; creation and approval workflow; calendar; unlimited users with per-user permissions; white-label client portal (from 10 brands for account manager). Source: [mLabs planos](https://mlabs.com.br/planos).
- **Affiliate/e-commerce:** not found in the pages read (no catalog, shop or commission features reported).
- **Pricing (BRL):** R$29,90/mo per managed brand, with annual plan option and up to 40% off annual (planos page calculator); Inbox + automations add-on R$19,90 per profile/mo on annual plan. Source: [mLabs blog](https://www.mlabs.com.br/blog/mlabs-planos/) and [mLabs planos](https://mlabs.com.br/planos). Conflict: the planos page shows no numeric prices in the fetched text; a 2021 TecMundo article cites older plans (R$5,90 basic) and is outdated. Free: 30-day trial, no card (per planos page).
- **Pay methods:** PIX, boleto, card up to 12 installments, PayPal (blog).
- **Limitations:** X publishing costs extra credits; Telegram absent.

### Etus (Brazilian)
- **Caveat on identity:** the official etus.com.br page fetched describes a media holding company ("MadTech e holding de mídia") with no social publishing product. The scheduling product found on third-party sites may belong to a different company or product line; confirm before any use.
- **Networks (B2B Stack listing):** Instagram, Facebook, LinkedIn, YouTube, X/Twitter, Tumblr, Pinterest, Google Business Profile. TikTok, Threads, Telegram and WhatsApp not listed. Source: [B2B Stack - Etus](https://www.b2bstack.com.br/product/etus).
- **Pricing:** B2B Stack lists "R$ 8,00 - Mensal" and a time-limited trial (unverified). Source: [B2B Stack compare Etus vs CoSchedule](https://www.b2bstack.com.br/compare/etus-vs-coschedule). Capterra page returned 403 (not read).
- **AI, approval, calendar, link-in-bio, affiliate features:** not verified.

### Postgrain (Brazilian)
- **Official page (fetched):** Instagram only. Scheduling of posts, bulk scheduling across Instagram accounts, DM replies, link adding on Stories and Reels. No Facebook, TikTok, Pinterest, Threads, Telegram or WhatsApp. No AI, no approval workflow, no affiliate/link-in-bio features described. 7-day free trial. Source: [postgrain.com](https://postgrain.com) (fetched page).
- **Pricing (third-party):** starts at R$29,99/mo; R$59,80 for 2 profiles, R$89,70 for 3, R$119,60 for 4. Sources: [Capterra](https://www.capterra.com/p/240242/Postgrain/) and [GetApp](https://www.getapp.com/all-software/a/postgrain/); these two listings repeat the same data. G2 says no pricing is published: [G2 Postgrain pricing](https://www.g2.com/products/postgrain/pricing).
- **Conclusion:** Postgrain is an Instagram-only scheduler; it does not compete with our multi-channel publishing.

### Buffer (international, USD)
- **Plans (buffer.com/pricing.md):** Free: up to 3 channels, 10 scheduled posts per channel, 1 user. Essentials: $6/channel/mo monthly, $5 yearly (channels 1-10); $4 (11-25); $3 (26-50); $1 (51+). Team: $12 monthly, $10 yearly (1-10); same tiers after; Team adds approval and unlimited users. Source: [Buffer pricing](https://buffer.com/pricing.md). Example: 25 channels = $120/mo Essentials, $180/mo Team (monthly).
- **Post limits:** unlimited scheduled posts on paid plans, fair-use cap of 5,000 per channel.
- **Networks:** Instagram (business/creator only), Facebook (Pages), TikTok (business profiles only), Pinterest (business and personal to publish), Threads, YouTube Shorts, Google Business Profile, LinkedIn, X, Bluesky, Mastodon. Telegram and WhatsApp not listed. Source: [Buffer pricing](https://buffer.com/pricing.md).
- **AI:** AI Assistant on all plans for creating, refining and repurposing content; community AI replies (5/week Free, unlimited paid). Source: [Buffer pricing](https://buffer.com/pricing.md). Video generation not mentioned.
- **Approval:** Team only ("manage who can draft and approve posts"). Source: [Buffer pricing](https://buffer.com/pricing.md).
- **Link-in-bio / affiliate / UTM:** not confirmed in the fetched page.
- **Limitations:** Instagram and TikTok publishing need business/professional accounts; 10-post queue cap on Free.

### Later (international, USD)
- **Plans (later.com/pricing, fetched):** monthly billing Starter $25, Growth $50, Scale $110. Annual billing $18,75, $37,50, $82,50 (per month). Source: [Later pricing](https://later.com/pricing/).
- **Structure:** "social sets" (one profile per network). Starter 1 set (8 profiles), Growth 2 sets (16), Scale 6 sets (48). Users 1 / 2 / 4. Scheduled posts per profile: 30 / 180 / unlimited. AI credits per month 5 / 50 / 100. Source: [Later pricing](https://later.com/pricing/).
- **Networks:** Instagram, Facebook, Threads, Pinterest, TikTok, LinkedIn, YouTube, Snapchat. Telegram and WhatsApp not listed. Source: [Later pricing](https://later.com/pricing/).
- **AI:** Caption Writer on all plans (1 credit per caption, or 3 ideas).
- **Approval:** Growth and Scale only; Starter lacks it. Source: [Later pricing](https://later.com/pricing/).
- **Link-in-bio:** included on Starter (analytics retention 1 year Starter/Growth, 2 years Scale). Source: [Later pricing](https://later.com/pricing/).
- **Add-ons:** extra social set $11,25/mo; extra user $3,75/mo; extra 100 AI credits $3,75/mo (Growth/Scale). Source: [Later pricing](https://later.com/pricing/).
- **Free:** conflict. Pricing page shows only paid plans plus a 14-day trial on all; SocialPilot says the help centre documents a free plan (1 set, 12 posts/profile/mo); SocialBu says none. Source: [SocialPilot Later pricing](https://www.socialpilot.co/insights/later-pricing). Treat as unverified.
- **Caveat:** SocialPilot figures and SocialBu differ on monthly rates ($25 vs $50 for Growth in SocialBu); the official page confirms $25/$50/$110 monthly.

### Metricool (Spanish-origin, USD/EUR)
- **Plans (metricool.com/pt/planos, partly parsed):** Free: 1 brand, up to 20 posts/month, no LinkedIn or X. Starter from about $20 (or $25, depending on billing; the page's two price sets are unlabeled). Advanced from about $53 (or $67). Custom above. Source: [Metricool planos](https://metricool.com/pt/planos/). BRL not shown. Brand limits in the text conflict ("Até 5" vs "Até 10" for Starter; "Até 15" vs up to 50 for Advanced).
- **Networks:** Instagram, Facebook, Threads, TikTok, YouTube, Pinterest, Twitch, Bluesky, Google Business Profile, Web/Blog, LinkedIn, X (add-on). Telegram and WhatsApp not mentioned.
- **AI:** AI assistant (5/20/35 credits per brand per month, plan mapping unclear); Metricool MCP on Free.
- **Approval:** Advanced and Custom only. Team and role management on Advanced. Source: [Metricool planos](https://metricool.com/pt/planos/).
- **Link-in-bio:** Starter includes multiple links; SmartLinks section not read.
- **Post limits:** unlimited on paid (fair use), 20/month Free.

### Hootsuite (international, USD)
- **Plans (hootsuite.com/pt/lp/plans):** Standard $99/user/mo annual (up to 10 social accounts; unlimited scheduling with a footnote); Professional $199/user/mo (unlimited accounts); Advanced $399/user/mo (unlimited accounts; team content review and approval); Enterprise custom with SSO. Source: [Hootsuite plans](https://www.hootsuite.com/pt/lp/plans). No BRL prices found.
- **Networks, AI-by-plan:** not stated clearly in the fetched text; the page says an AI assistant "Wisdom" runs on all plans; caption generator and hashtag generator mentioned but not tied to a plan.
- **Trial:** 14 days; trial accounts limited to 10-20 posts per day, no bulk scheduling.
- **Assessment:** priced for agencies; per-user pricing makes it expensive for a small team.

### Publer (international)
- **Not retrieved.** Both the pricing page fetch attempts failed with a redirect loop. Gap: plans, networks (especially Telegram, Pinterest, TikTok), AI and approval features remain unverified.

### Other tools popular in Brazil
- Not researched in this pass (Fanpage Karma, Agendor-style CRMs, Canva scheduling, Ayrshare-style APIs). Gap.

## Key findings for benchmarking

1. No tool reviewed publishes to Telegram. Our Telegram channel is a differentiator, not a parity gap.
2. Pinterest, Threads, TikTok, YouTube Shorts and Instagram Reels are covered by mLabs, Buffer, Later and Metricool. mLabs is the only Brazilian tool confirmed to cover all of our seven channels except Telegram (WhatsApp listed but not publishing-confirmed).
3. Approval workflows are gated behind mid-to-high tiers everywhere: Buffer Team, Later Growth, Metricool Advanced, Hootsuite Advanced, mLabs included on its planos page. Our approval flow is a real differentiator if kept simple.
4. Affiliate-specific features (product catalog, link tracking, commission tracking) were not found in any tool's primary pages. Later and Metricool have link-in-bio/SmartLinks. This is a possible gap for those tools, not confirmed.
5. Platform rules matter more than tool features: Instagram 100 posts/24 h (verify), TikTok private-only until audited. Both apply to our app directly.

## Gaps and unverified items
- Publer pricing and features (fetch failed).
- Etus: official site is a holding company; the B2B Stack price and channel list are the only source. Possibly a different product.
- Postgrain prices come from Capterra/GetApp reposts only.
- Metricool billing period behind its two price sets is unlabeled.
- Later free plan: conflicting sources.
- Hootsuite network list and AI-by-plan not stated in the page.
- No BRL pricing for Buffer, Later, Metricool or Hootsuite was found.
- No G2/Capterra review data gathered (Capterra blocked with 403).
- Repurposing and video generation for mLabs, Metricool, Hootsuite: not confirmed.
- Other Brazilian tools beyond the eight listed were not researched.

## Sources cited
- [mLabs planos](https://mlabs.com.br/planos)
- [mLabs planos blog, 25 Jul 2025](https://www.mlabs.com.br/blog/mlabs-planos/)
- [mLabs integrações](https://www.mlabs.com.br/integracoes)
- [B2B Stack - Etus](https://www.b2bstack.com.br/product/etus)
- [Etus official site](https://etus.com.br) (holding company page, not a product page)
- [Capterra Postgrain](https://www.capterra.com/p/240242/Postgrain/)
- [GetApp Postgrain](https://www.getapp.com/all-software/a/postgrain/)
- [G2 Postgrain pricing](https://www.g2.com/products/postgrain/pricing)
- [postgrain.com](https://postgrain.com)
- [Buffer pricing](https://buffer.com/pricing.md)
- [Later pricing](https://later.com/pricing/)
- [SocialPilot Later pricing](https://www.socialpilot.co/insights/later-pricing)
- [Metricool planos](https://metricool.com/pt/planos/)
- [Hootsuite plans](https://www.hootsuite.com/pt/lp/plans)
- [Meta Content Publishing](https://developers.facebook.com/docs/instagram-platform/content-publishing/)
- [Meta IG User Content Publishing Limit](https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-user/content_publishing_limit)
- [bundle.social Instagram rate limits](https://bundle.social/blog/instagram-api-rate-limits)
- [TikTok Direct Post reference](https://developers.tiktok.com/docs/en/content-posting-api-reference-direct-post)
- [TikTok Content Sharing Guidelines](https://developers.tiktok.com/docs/en/content-sharing-guidelines)
- [adaptlypost TikTok audit blog](https://adaptlypost.com/blog/why-does-my-app-need-approval-post-tiktok) (third-party)
