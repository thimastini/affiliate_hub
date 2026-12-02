---
title: Platform apps — what we registered and what we typed in each form
description: One place to track our developer apps on each platform, their status, and the exact text we submitted, so re-applying or fixing a form starts from what was actually sent.
tags: [setup, pinterest, tiktok, meta, youtube, firebase, tracking]
last_verified: 2026-12-02
confidence: high
---

# Platform apps

This repo is public. Keep secrets (keys, tokens, client secrets) and personal data (names, emails) out of this file. IDs and public URLs are fine.

**Shared links used in every form:**

| What | Value |
|---|---|
| Website | `https://achados.fiders.com.br/` |
| Privacy policy | `https://achados.fiders.com.br/privacidade/` |
| Terms | `https://achados.fiders.com.br/termos/` |
| Hub (OAuth returns) | `https://hub.fiders.com.br/api/<platform>/callback` |
| Verified domain | `fiders.com.br` (TikTok, via a DNS TXT record in Cloudflare) |

| Platform | App | Status (2026-12-02) | How-to |
|---|---|---|---|
| Pinterest | FID Achadinhos Hub | **Trial access denied** | [11-pinterest-setup.md](11-pinterest-setup.md) |
| TikTok | FID Achadinhos Hub (app `7714618899878430726`) | Sandbox; not submitted for review on purpose | [12-tiktok-setup.md](12-tiktok-setup.md) |
| Meta (Instagram) | FID Achadinhos Hub (app `1010313608263542`) | Development mode, Standard Access, no review needed | [13-instagram-setup.md](13-instagram-setup.md) |
| Google Cloud (YouTube) | FID Achadinhos Hub | Consent screen "In production", unverified | [14-youtube-setup.md](14-youtube-setup.md) |
| Firebase | project `fid-affiliate-hub` | Live: Google sign-in for the hub | — |

## Pinterest

Form at <https://developers.pinterest.com/apps/connect/>, submitted 2026-12-02. Denied by email the same day, with no reason given.

| Field | What we sent |
|---|---|
| App name | FID Achadinhos Hub |
| Company website | `https://achados.fiders.com.br` |
| Privacy policy | `https://achados.fiders.com.br/privacidade/` |
| App description | Publishes my own affiliate product pins (title, description, product photo and my affiliate link) to my own Pinterest boards from my personal posting dashboard. It reads only my own boards to choose where to pin. It does not access other users' data. |
| Who else gets access | No one. Only I use it, for my own Pinterest account. |
| Use case | Pin creation & scheduling |
| Audience | Creators |
| Pins and boards data | Yes, mine |
| Developer purpose | Personal API access |

**Why it was most likely denied.** Pinterest lists two reasons for denying Trial access ([access tiers](https://developers.pinterest.com/docs/key-concepts/access-tiers/)): an inaccurate or inaccessible privacy policy, and an incomplete or unclear app description. Both fit:

1. **The privacy policy doesn't describe the app.** The page is about the link page's visitors only. It never names "FID Achadinhos Hub", never mentions Pinterest or what the app does with Pinterest data (tokens, boards, pins), and gives no contact email. Rights requests are sent "through the social networks", and the responsible party is "Achadinhos", not the app's name. It is also Portuguese-only.
2. **The description leaves out what reviewers check.** The [developer guidelines](https://policy.pinterest.com/en/developer-guidelines) forbid actions "without their specific knowledge and consent". For scheduling, "the end user must choose each Pin to be published". Our hub does exactly that: nothing posts until the owner approves each draft by hand. The form never said so, and "affiliate pins" plus "automatically" reads like a spam bot.

**Before re-applying:**

- **Privacy policy:** add a section for the hub app, in English or bilingual. It should:
  - name FID Achadinhos Hub;
  - say it uses Pinterest only for the owner's own account, via OAuth;
  - list what it stores and why (the access token, the board list, the IDs of pins it created) and that it is kept on our server and never shared or sold;
  - explain how to delete it (disconnect in the hub, or revoke the app in Pinterest);
  - give a contact email.
- **Description:** describe the real flow:
  - the hub suggests a product and writes a draft;
  - the owner reviews, edits and approves each Pin one by one;
  - the approved Pin is published to the owner's board at the chosen time;
  - every Pin is marked as an ad (#publi) and links to the product with the owner's affiliate link;
  - volume is a few Pins a day;
  - scopes used: `boards:read`, `boards:write`, `pins:read`, `pins:write`.
- **Appeal or re-apply:** first file a ticket under "Pinterest API and Developer Tools" at <https://help.pinterest.com/contact/>, asking which rule was missed. Don't create a new app under another name: the guidelines forbid reconnecting "a substantially similar app" after a removal.
- **Standard access later:** this will need a demo video showing the real OAuth sign-in and a Pin being created live, even for a single user.

## TikTok

Developer portal: app `7714618899878430726`, used through its Sandbox (`7714622917012391942`). A personal tool can't pass TikTok's audit, so posts stay private until the owner publishes them by hand.

| Field | What we sent |
|---|---|
| App name | FID Achadinhos Hub |
| Category | Shopping |
| Description | Publishes our own product videos and photos to our own TikTok account from our affiliate deals hub. |
| Website / Terms / Privacy | the shared links above |
| Platform | Web |
| Products | Login Kit, Content Posting API (Direct Post on) |
| Scopes | `user.info.basic`, `video.upload`, `video.publish` |
| Redirect URI | `https://hub.fiders.com.br/api/tiktok/callback` |
| URL properties | Domain `fiders.com.br` (DNS TXT) |
| Sandbox target user | the owner's TikTok account |

Product and scope explanation (sent as typed):

> FID Achadinhos Hub is a private tool used only by its owner to publish our own product-deal videos and photos to our own TikTok account. Login Kit (user.info.basic): the owner clicks "Conectar TikTok" in the hub settings, signs in with TikTok and authorizes the app; we store the tokens on our server and show only the connection status. Content Posting API (video.upload): in "Rascunho no app" mode, at the scheduled time the hub uploads the video (FILE_UPLOAD) or photos (PULL_FROM_URL from our verified domain) to the owner's TikTok inbox as a draft to finish in the app. Content Posting API (video.publish, Direct Post): in "Postagem direta" mode, the hub checks creator_info and posts the video or photo carousel directly to the owner's profile with privacy SELF_ONLY; the owner reviews it and makes it public in the TikTok app, turning on content disclosure when needed. No other users, no data sharing.

## Meta (Instagram)

App `1010313608263542`, use case "Manage messaging & content on Instagram", with Instagram API with Unified Login.

| Field | What we sent |
|---|---|
| App name | FID Achadinhos Hub |
| Business portfolio | FID Achadinhos Hub (unverified), with the owner's name and email as contact |
| Login configuration | System-user token that never expires; asset: Instagram account; `instagram_basic`, `instagram_content_publish` |
| Redirect URL | `https://hub.fiders.com.br/api/instagram/callback` |
| Roles | the owner's Instagram account as Instagram Tester |

## Google Cloud (YouTube)

Per [14-youtube-setup.md](14-youtube-setup.md). These form entries weren't typed in a session we have a record of, so check them against the console.

| Field | What the guide says to send |
|---|---|
| Project | FID Achadinhos Hub |
| API | YouTube Data API v3 |
| Branding | app name "FID Achadinhos Hub", support email = owner, home/privacy/terms = the shared links |
| Audience | External, published ("In production"), unverified |
| OAuth client | Web application, redirect `https://hub.fiders.com.br/api/youtube/callback` |

## Firebase

Project `fid-affiliate-hub`, used for the hub's own sign-in, not for posting.

| Setting | Value |
|---|---|
| Firestore | `(default)` in `southamerica-east1`, Spark (free) plan |
| Web app | "hub", appId `1:335125504700:web:e638941881b7c6ba9966b9` |
| Google sign-in | on; public name "Affiliate Hub"; support email = owner |
| Authorized domains | `localhost`, `fid-affiliate-hub.firebaseapp.com`, `fid-affiliate-hub.web.app`, `hub.fiders.com.br` |
| Server key | service account JSON at `/opt/apps/affiliate_hub/firebase-sa.json` on the VPS (never in git) |
