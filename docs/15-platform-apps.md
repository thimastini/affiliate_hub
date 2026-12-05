---
title: Platform apps — what we registered and what we typed in each form
description: One place to track our developer apps on each platform, their status, and the exact text we submitted, so re-applying or fixing a form starts from what was actually sent.
tags: [setup, pinterest, tiktok, meta, threads, youtube, firebase, tracking]
last_verified: 2026-12-02
confidence: high
---

# Platform apps

This repo is public. Keep secrets (keys, tokens, client secrets) and personal data (names, emails) out of this file. IDs and public URLs are fine.

**What the hub is now:** since 2026-12-02 the hub is a multi-user service, not a personal tool. Each person signs in with Google and gets their own separate drafts, settings and connected accounts. Today that's three approved creators (the owner and two family members); opening it to the public may come later. Every form filled in before this date described a personal tool ("only I use it"). Re-applications must describe the multi-user service and how each person connects their own account.

**Names (since 2026-12-05):**

| Name | Used for |
|---|---|
| Grabby | our app and the @grabbybr channels: its screens, page title and how the privacy policy and terms refer to it ([brand guide](brand/README.md)) |
| FID Game Studio | the company: who runs the app and the deals page (the LGPD controller), business portfolios, developer accounts |
| Grabby App | the app as registered on each platform (Pinterest, Meta, TikTok, Google); the privacy policy says the app appears under this name |

Settings that still carry older names and need renaming in their consoles: the app itself on Pinterest, TikTok, Meta and the Google consent screen (FID Achadinhos Hub → Grabby App, so it matches the privacy policy), the Meta business portfolio (to FID Game Studio) and the Firebase Google sign-in public name (to Grabby).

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
| Pinterest | FID Achadinhos Hub (rename to Grabby App) | **Trial access denied** | [11-pinterest-setup.md](11-pinterest-setup.md) |
| TikTok | FID Achadinhos Hub, rename to Grabby App (app `7714618899878430726`) | Sandbox; not submitted (as a personal tool it couldn't pass the audit; as a multi-user service it now can apply) | [12-tiktok-setup.md](12-tiktok-setup.md) |
| Meta (Instagram) | FID Achadinhos Hub, rename to Grabby App (app `1010313608263542`) | Development mode, Standard Access, no review needed | [13-instagram-setup.md](13-instagram-setup.md) |
| Meta (Threads) | same app, Threads use case | In code (2026-12-02); use case not yet added | [Threads](#threads) below |
| Google Cloud (YouTube) | FID Achadinhos Hub (rename to Grabby App) | Consent screen "In production", unverified | [14-youtube-setup.md](14-youtube-setup.md) |
| Firebase | project `fid-affiliate-hub` | Live: Google sign-in for the hub | — |

**What each person sets up in Ajustes → Integrações (since 2026-12-02):** every tab shows numbered steps.

- **Shopee:** the person pastes their own App ID and secret from affiliate.shopee.com.br → Open API. The hub runs one test search before saving, and the secret is never shown again. Commissions go to whoever's keys made the link. Without keys, the person gets sample products. Only the owner (the first email in `ALLOWED_EMAILS`) falls back to `SHOPEE_APP_ID`/`SHOPEE_APP_SECRET` from the server.
- **Telegram:** one shared hub bot (`TELEGRAM_BOT_TOKEN`). The person adds the bot as an admin of their own channel with "Publicar mensagens", then types the `@canal` or `t.me/…` link. The hub checks the bot can post there before saving, and offers a test message. There is no server channel: the owner connects one the same way.
- **O que publicar:** for each channel, the person picks the formats it may post (video, album/carousel, photo, text, as the platform allows). Each post uses the first allowed format the draft has. If the draft has none of them, it skips that channel.
- Pinterest, Instagram and Facebook (one shared Meta login), Threads (its own login), TikTok and YouTube are connected through each platform's own sign-in (sections below). Their app keys stay on the server.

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

**Second app (form filled 2026-12-04).** The first app stayed "Trial access denied" and the ticket got no answer, so a new connect request was filled in (submitted by the owner, who also passes the form's reCAPTCHA):

| Field | What we typed |
|---|---|
| App name | FID Achadinhos Hub |
| Company name | FID Game Studio |
| Company website | `https://fiders.com.br` (the studio's site; the deals page can be empty) |
| Privacy policy | `https://achados.fiders.com.br/privacidade/#en` (opens the English version) |
| Developer purpose | Consumer experience (business, merchant, customers, or users at scale); with it the form doesn't ask who gets access |
| Use case | Pin creation & scheduling |
| Audience | Creators |
| Reads Pins and/or Boards data | Yes, mine |

App purpose, as typed. It doesn't name hub.fiders.com.br: the hub is reachable only on the owner's tailnet, so reviewers couldn't open it. App icon: [`docs/brand/web/grabby-app-icon-1024.png`](brand/web/grabby-app-icon-1024.png).

> Achadinhos Hub is a web app by FID Game Studio that helps content creators in Brazil publish product-recommendation Pins to their own Pinterest boards.
>
> How it works:
> 1. The creator signs in to Achadinhos Hub and connects their own Pinterest account through Pinterest's OAuth screen, then picks one of their own boards.
> 2. The hub suggests a product and helps the creator draft a Pin: title, description, product photo and a link to the product with the creator's own affiliate link.
> 3. The creator reviews, edits and approves each Pin individually. Nothing is published without that approval.
> 4. Each approved Pin is created on the creator's chosen board at a time from the posting schedule the creator set, or right away if they choose. Volume is a few Pins per day.
>
> Every Pin is clearly disclosed as an ad. We read only the creator's account name and board list, live, and never store them; we keep only the access token, the chosen board ID and the IDs of the Pins we created. Creators can disconnect at any time, which deletes their token immediately.
>
> Scopes: user_accounts:read, boards:read, boards:write, pins:read, pins:write.

The privacy policy and terms were updated the same day: no "limited to approved creators" line, and the policy says how to revoke Pinterest access (Settings → Security → Apps logins).

**Why it was most likely denied.** Pinterest lists two reasons for denying Trial access ([access tiers](https://developers.pinterest.com/docs/key-concepts/access-tiers/)): an inaccurate or inaccessible privacy policy, and an incomplete or unclear app description. Both fit:

1. **The privacy policy doesn't describe the app.** The page is about the link page's visitors only. It never names "FID Achadinhos Hub", never mentions Pinterest or what the app does with Pinterest data (tokens, boards, pins), and gives no contact email. Rights requests are sent "through the social networks", and the responsible party is "Achadinhos", not the app's name. It is also Portuguese-only.
2. **The description leaves out what reviewers check.** The [developer guidelines](https://policy.pinterest.com/en/developer-guidelines) forbid actions "without their specific knowledge and consent". For scheduling, "the end user must choose each Pin to be published". Our hub does exactly that: nothing posts until the owner approves each draft by hand. The form never said so, and "affiliate pins" plus "automatically" reads like a spam bot.

**Before re-applying:**

- **Per-person Pinterest login (done in code, 2026-12-02):** each person clicks "Conectar Pinterest" in Ajustes, signs in with their own account (OAuth) and picks a board. Before it works, register the redirect URI `https://hub.fiders.com.br/api/pinterest/callback` on the app and put `PINTEREST_APP_ID`/`PINTEREST_APP_SECRET` on the server ([11-pinterest-setup.md](11-pinterest-setup.md)). Scopes requested: `boards:read`, `boards:write`, `pins:read`, `pins:write`, `user_accounts:read`. Pinterest's Standard access requires a demo video of exactly this sign-in.
- **Form answers:** describe the multi-user service, not "Personal API access". Who gets access: approved creators (access is currently limited to them, three today; possibly the public later), each connecting and posting only to their own Pinterest account.
- **Privacy policy:** add a section for the hub app, in English or bilingual. It should:
  - name Grabby App and who runs it;
  - cover the hub's users: Google sign-in (name and email), and their drafts and settings stored in Google Firestore (São Paulo region);
  - say each person's Pinterest account is used only for that person, via OAuth;
  - list what it stores and why (the access token, the board list, the IDs of pins it created) and that it is kept on our server and never shared or sold;
  - explain how to delete it (disconnect in the hub, or revoke the app in Pinterest);
  - give a contact email.
- **Description:** describe the real flow:
  - a creator signs in and connects their own Pinterest account;
  - the hub suggests a product and writes a draft;
  - the creator reviews, edits and approves each Pin one by one;
  - the approved Pin is published to the creator's own board at the chosen time;
  - every Pin is marked as an ad (#publi) and links to the product with the creator's own affiliate link;
  - volume is a few Pins a day;
  - scopes used: `boards:read`, `boards:write`, `pins:read`, `pins:write`, `user_accounts:read`.
- **Appeal or re-apply:** first file a ticket under "Pinterest API and Developer Tools" at <https://help.pinterest.com/contact/>, asking which rule was missed. A new app is allowed: the guidelines forbid reconnecting "a substantially similar app" only after Pinterest *removes* one, and a Trial denial isn't a removal.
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

## Meta (Instagram and Facebook)

App `1010313608263542`, use case "Manage messaging & content on Instagram", with Instagram API with Unified Login.

**Facebook Page publishing (added in code 2026-12-02):** one login for Instagram and the Page. To do in the App Dashboard: add the Page permissions (`pages_show_list`, `pages_read_engagement`, `pages_manage_posts`) and the Page asset to the login configuration (the Page permissions may need the "Manage everything on your Page" use case added to the app; not yet checked), and change its redirect URL to `https://hub.fiders.com.br/api/meta/callback`. Server keys are now `META_APP_ID`, `META_APP_SECRET`, `META_CONFIG_ID` ([13-instagram-setup.md](13-instagram-setup.md)).

| Field | What we sent |
|---|---|
| App name | FID Achadinhos Hub |
| Business portfolio | FID Achadinhos Hub (unverified), with the owner's name and email as contact. To rename: FID Game Studio |
| Login configuration | System-user token that never expires; asset: Instagram account; `instagram_basic`, `instagram_content_publish` |
| Redirect URL | `https://hub.fiders.com.br/api/instagram/callback` |
| Roles | the owner's Instagram account as Instagram Tester |

In development mode only accounts with a role on the app can connect, so each family member needs their Instagram account added as a tester. Opening the hub to the public needs Meta's App Review (Advanced Access) and a verified business portfolio.

## Threads

Same Meta app, but Threads has its own login, its own Threads app ID and secret, and its own testers. It can't share the Instagram/Facebook login.

**To do in the App Dashboard:**
- Add the use case "Access the Threads API" with `threads_basic` and `threads_content_publish`.
- Under Use cases → Threads → Settings, register the redirect callback `https://hub.fiders.com.br/api/threads/callback`, and the uninstall/delete callbacks if it asks.
- Under App roles, add each person's Threads profile as a Threads Tester. They accept it in the Threads app (Settings → Account → Website permissions).
- Copy the Threads app ID and secret to the server as `THREADS_APP_ID` and `THREADS_APP_SECRET`. Use the command from [13-instagram-setup.md](13-instagram-setup.md) with those two names in place of the `META_*` ones.

**How the hub uses it:**
- The login gives a 60-day token. The hub renews it once it's a week old, when publishing and in the daily cleanup run. If it lapses anyway, the tab says "O login expirou".
- Posts are public: video, a carousel of 2 to 20 photos, one photo, or text with a link preview.
- The text is the Social caption plus "🛒 link", cut to 500 bytes. The link and the `#publi` in the first sentence always stay. There are no hashtags, because Threads takes one topic tag per post.
- Sample products only get simulated posts.
- Limit: 250 posts per profile per 24 hours.

## Shopee Video (not built)

Checked 2026-12-02. Shopee's [Shopee Video API guide](https://open.shopee.com/developer-guide/706) lets affiliates post through the Open Platform, which is separate from the Affiliate Open API the hub uses:
- **Signing in:** each person authorizes the app with `auth_type=user`.
- **Uploading:** in parts, up to 1 GB and 3 to 180 seconds. Videos only.
- **Post details:** a caption of at most 150 characters, up to 6 linked products, and a required `aigc_label` (AI content) flag. Shopee can schedule the post itself.

**Blocked on the developer account.** In the Brazil console the profile must be one of two types:
- "Shopee Seller": for apps serving only your own shop. It needs an ID or business registration document.
- "Third-party Partner Platform (ISV)": it needs a CNPJ, the registration document and test credentials.

We have no CNPJ, so it's parked. Still unknown until a profile is approved:
- whether the "Shopee Video Management" app type is offered;
- whether Shopee enables each person separately (the "needs to be in toggle" error);
- whether linked products pay the affiliate commission.

## Google Cloud (YouTube)

Per [14-youtube-setup.md](14-youtube-setup.md). These form entries weren't typed in a session we have a record of, so check them against the console.

| Field | What the guide says to send |
|---|---|
| Project | FID Achadinhos Hub |
| API | YouTube Data API v3 |
| Branding | app name "FID Achadinhos Hub", support email = owner, home/privacy/terms = the shared links |
| Audience | External, published ("In production"), unverified |
| OAuth client | Web application, redirect `https://hub.fiders.com.br/api/youtube/callback` |

Unverified, the consent screen shows the "Google hasn't verified this app" warning and is capped at 100 users. That's fine for the family; opening it to the public needs Google's verification of the app and its YouTube scopes.

## Firebase

Project `fid-affiliate-hub`, used for the hub's own sign-in, not for posting.

| Setting | Value |
|---|---|
| Firestore | `(default)` in `southamerica-east1`, Spark (free) plan |
| Web app | "hub", appId `1:335125504700:web:e638941881b7c6ba9966b9` |
| Google sign-in | on; public name "Affiliate Hub" (to rename: Achadinhos Hub); support email = owner |
| Authorized domains | `localhost`, `fid-affiliate-hub.firebaseapp.com`, `fid-affiliate-hub.web.app`, `hub.fiders.com.br` |
| Server key | service account JSON at `/opt/apps/affiliate_hub/firebase-sa.json` on the VPS (never in git) |
