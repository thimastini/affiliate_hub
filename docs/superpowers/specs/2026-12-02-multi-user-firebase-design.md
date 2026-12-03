# Multi-user hub on Firebase: design

> **Update 2026-12-03:** the data moved from Firestore to a local SQLite file; Firebase stays for sign-in only. See `2026-12-03-local-sqlite-design.md`.

Status: draft for approval, 2026-12-02. Firebase project: `fid-affiliate-hub` (created).

## Intent

Thiago wants his wife and brother to use the Affiliate Hub with their own accounts. Each person runs their own affiliate business here: their own Shopee affiliate account, social accounts, Telegram channel, link page and commissions. Nobody sees anyone else's data.

Along the way, the hub moves from SQLite to Firestore, and the public link page becomes a small "Linktree" of our own at achados.fiders.com.br, with one page per person.

The whole thing stays on Firebase's free Spark plan.

### Goals
- Google sign-in for three allow-listed people. Each person gets separate data, settings, connected accounts and a link page.
- Firestore replaces SQLite. Uploaded photos and videos stay on the server's disk.
- Product search favors quality over quantity: a few strong candidates a day per person, not thousands, so every draft can actually be reviewed.
- Link pages at `achados.fiders.com.br/<handle>/` with a profile header (photo, bio, social icons, a few custom links) above the product shop.
- Google Analytics on the link pages (with consent) and in the hub. Performance Monitoring. Web push alerts.
- Local runs and tests use the Firebase emulators with a test account, never a real login (as in my-bank).

### Non-goals
- Public sign-up. Only allow-listed emails get in. The hub stays Tailnet-only, and the other two join Tailscale later.
- Cloud Storage, Functions, Extensions: all need the paid Blaze plan.
- Crashlytics: its stable SDKs are mobile-only, and the web SDK is a preview that needs Blaze.
- Firebase Hosting. Caddy keeps serving the link pages.
- Sharing data between people, teams or roles. Each account is a separate business.
- Migrating today's data. The live database only holds sample data. TikTok must be connected again, and Instagram and YouTube connected for the first time.

### Anti-goals (a failure even if it works)
- Going over the free quota on an ordinary day, which takes the hub down until midnight Pacific.
- One person's keys, tokens, drafts or earnings showing up for another.
- The public link page calling the hub, or loading anything beyond Google Analytics after consent.
- Sample (fixture) data reaching a public channel.

## Approaches considered

1. **Firebase login only; keep SQLite and local files.** Every table and setting gets an owner. Lowest risk, no quota, no rewrite.
2. **Firebase login plus Firestore; files stay on the server.** Free only if the app is shaped for the quota (below). Needs a rewrite of the data layer and its tests.
3. **Switch to Blaze for Firestore and Storage.** Needs a card and a budget alert. No longer the free plan, and the same rewrite as option 2.

**Chosen: 2** (Thiago's call). He chose it on the condition that the sizing holds, falling back to 1 if it doesn't. The sizing below holds with room to spare. Once the hub is built on Firestore, falling back means a second rewrite. So if usage creeps up after launch, the plan is to tune reads (caching, fewer refreshes) rather than revert.

## Free-tier budget

Spark gives Firestore 1 GiB stored, 50,000 reads, 20,000 writes and 20,000 deletes a day, reset at midnight Pacific. Each document a query returns costs 1 read, and a query that returns nothing still costs 1. Count and sum aggregations cost 1 read per 1,000 index entries.

Estimate for 3 people on an ordinary day:

| Source | Writes | Reads |
|---|---|---|
| Product search (quality-first: about 10 products kept per person per day) | ~100 | ~300 |
| Drafts and AI call logs (~10 drafts per person) | ~150 | ~300 |
| Posts (~10 per person, up to 6 channels, plus a post counter) | ~200 | ~600 |
| Scheduler: 288 publishing checks a day per person, one job-status write each, settings cached per run | ~900 | ~5,000 |
| Link page rebuild, only after something changed (its item list is kept on the server's disk) | 0 | ~0 |
| Hub use (~30 page loads a day per person; lists paged at 50; totals via count and sum; job status from memory, no polling reads; media served by path with no lookup) | ~100 | ~15,000 |
| **Total** | **~1,500 (7%)** | **~21,000 (42%)** |

The rules that make this hold, all part of the design:
- The search scores Shopee's results in memory and saves only the winners.
- Product docs carry the latest commission. There's no offer history.
- Posts carry a copy of what the link page and earnings need (name, price, image, niche, channel), so neither has to look anything up.
- The link page is rebuilt only when something changed. Today it's rebuilt every 5 minutes, which on Firestore would cost over 250,000 reads a day.
- Scheduler runs that do nothing update one status doc and add no history row.
- Lists are paged. Totals use count and sum aggregations, or read only the period's conversions (a few dozen a month).
- Job status served from memory. The scheduler process keeps each person's last run per job in memory, writing it through to `jobs/{name}`. `/api/jobs` reads memory, never Firestore. The SPA polls job status every 10 s only while a job is running; otherwise it refetches on window focus.
- Media served by path. Files live at `/data/media/<uid>/<draft_id>/<hex>.<ext>` and are served from `/api/media/<draft_id>/<file>`. The server checks the path against the session's uid, with no document read per image.
- Search checks only the winners. After scoring in memory, the search reads the top ~30 candidates' product docs in one `get_all` (to see which already exist or are excluded), then saves the top N.
- Sessions cached. A verified session cookie and its `users/{uid}` doc are cached in memory for 5 minutes.

Storage: each person's docs come to well under 50 MB a year.

## Architecture

```
Browser (Tailnet) ──► Caddy ──► FastAPI (one container)
  hub SPA: Firebase JS SDK              │  firebase-admin: verifies sign-ins, reads/writes Firestore,
  (Auth, Analytics, Performance,        │  sends push alerts
   Messaging)                           │  APScheduler: per-person jobs
                                        ▼
                         Firestore (southamerica-east1)   /data/media/<uid>/... (disk)
                                        │
                     writes static files ▼
Internet ──► Caddy ──► achados.fiders.com.br  (/<handle>/, /<handle>/video/, /privacidade/, /termos/, /m/)
                         + gtag.js after consent
```

### Sign-in and sessions
- **Sign-in:** Google sign-in through the Firebase JS SDK, as a popup, with authDomain `fid-affiliate-hub.firebaseapp.com`. `hub.fiders.com.br` is added to Authentication's authorized domains.
- **Session cookie:** after sign-in, the SPA posts the ID token to `POST /api/session`. The server:
  - verifies it with `firebase-admin`;
  - checks the email against `ALLOWED_EMAILS` (server setting);
  - sets a Firebase **session cookie**: HttpOnly, Secure, SameSite=Lax, 14 days.

  Every API call, media file load and OAuth "connect" link carries that cookie. It works for plain browser navigations too, which a bearer header can't. Lax lets the cookie come back on Google, Meta and TikTok redirects.
- **Protection:** every `/api/*` route except `/api/session` and `/api/health` requires the cookie and checks it with `verify_session_cookie(check_revoked=True)`. The result is cached in memory for 5 minutes. Requests that change data must send `Content-Type: application/json` (or multipart for uploads) and pass a same-origin `Origin` check (CSRF).
- **First sign-in:** an allow-listed email's first sign-in creates `users/{uid}`. The person then chooses a link-page handle and enters their Shopee keys in Ajustes.
- **Sign-out:** `DELETE /api/session` clears the cookie and revokes the session's refresh tokens.

### Firestore data model
All access is server-side through the Admin SDK. Firestore security rules deny every client read and write (`allow read, write: if false`), so the browser never touches Firestore directly. Server code reaches a person's data only through a store module built around a `uid`, so a missing owner filter can't happen by accident.

| Path | Contents (main fields) |
|---|---|
| `users/{uid}` | email, display name, handle, `post_seq` (counter), settings: `llm`, `posting_window`, `schedules`, `integrations` (on/off), `tiktok_mode`, `bio` (title, subtitle, photo URL, social links, custom links), `drafts_per_day` (default 5, 1–30) |
| `users/{uid}/private/{name}` | Secrets and tokens: `shopee` (app id, secret), `telegram` (channel id), `pinterest_tokens` (+ board), `instagram_tokens`, `tiktok_tokens`, `youtube_tokens`. Never returned by the API. |
| `users/{uid}/niches/{id}` | name, keywords, enabled |
| `users/{uid}/products/{program}_{external_id}` | title, url, image, price, rating, sales, shop, niche id, pinned, excluded, score, the latest commission and extra commission, seen_at, updated_at, program (`shopee` or `fixture`) |
| `users/{uid}/drafts/{id}` | today's Draft fields, plus `media` (an array of uploads: kind, type, size, stored name, original name, position) |
| `users/{uid}/posts/{n}` | n = number from `post_seq` (the card's "#n" and the sub-ID). draft id, channel, external id, sub_id, link, published_at, plus copies of product title, price, image, niche and draft headline |
| `users/{uid}/conversions/{order}_{sub_id}` | order value, commission, status, ordered_at, plus the post's channel, niche and product (filled in at import) |
| `users/{uid}/jobs/{name}` | last run: started, finished, status, message |
| `users/{uid}/jobRuns/{id}` | history, only for runs that did something or failed. Kept 30 days. |
| `users/{uid}/llmCalls/{id}` | today's LlmCall fields. Kept 30 days. |
| `users/{uid}/devices/{token}` | push tokens: created, user agent |
| `handles/{handle}` | uid. Claimed in a transaction, so handles are unique. |
| `oauthStates/{state}` | uid, provider, created. One use, 15 minutes. |

Two related changes:
- The `Program` table goes away. "fixture" vs "shopee" is a field. A person without Shopee keys runs on sample data, and the sample-data guard applies per person.
- IDs become strings. Draft and other IDs change from integers to Firestore IDs in the API and the frontend types. Post numbers stay integers, per person.

### Server code
- **Data layer:** SQLAlchemy, Alembic, `migrations/` and the SQLite volume are removed. A small `app/store/` package (one module per entity) wraps the Firestore client and gives typed functions such as `drafts.list(uid, status, page)`. Services and jobs take `(db, uid)` where they took `session` today.
- **Shared configuration (server settings file):**
  - `ALLOWED_EMAILS` and `GOOGLE_APPLICATION_CREDENTIALS` (the service-account file, mounted read-only, never in git);
  - `PUBLISH_ENABLED`;
  - the TikTok, Meta and Google app keys, the Telegram bot token, the Pinterest app ID and secret, and the OpenRouter key.
  - Removed: `SHOPEE_*`, `TELEGRAM_CHANNEL_ID`, `PINTEREST_ACCESS_TOKEN` and `PINTEREST_BOARD_ID`. They move to each person's Ajustes.
- **Per-person settings in Ajustes:**
  - **Shopee keys:** entered in a form and stored in `private/shopee`. The page shows only whether they're set.
  - **Telegram:** each person adds the shared bot as an admin of their channel and enters the channel. A "test" button sends a message to check it.
  - **Pinterest:** becomes an OAuth login, like TikTok: our app, each person's account, then a board picker. Sandbox stays an option while the app is on Trial access.
- **Scheduler:** one APScheduler with one job per person per task (`publish_due:<uid>` and so on), each using that person's own schedule. Jobs for one person never run twice at once. A person's job builds its context from their settings and secrets, read once per run.
- **Quality-first search:** for each enabled niche and keyword, fetch up to 3 pages, combine and dedupe, and score in memory. Then read the top ~30 candidates' docs in one `get_all` to drop excluded ones and spot existing ones. Only about twice `drafts_per_day` are saved (the spares cover rejections), plus updates to pinned products. - **Drafts per day:** one total across all niches, default 5, adjustable from 1 to 30 in Ajustes. It replaces today's 5 per niche. Niches take turns: each puts forward its best unposted product, then its second best, until the total is reached. A niche with no good candidate that day passes its turn instead of filling it with a weak product.
- **Capacity check:** a draft costs about 20 writes and 26 reads over its life (6 channels, worst case). Fixed costs are about 2,400 reads and 350 writes per person per day. So the free tier allows about 300 drafts per person per day, and the 30 cap is far below that. The real ceilings are YouTube's ~100 uploads a day for the whole project, Instagram's 50–100 posts a day per account, and the AI's rate limits.
- **Retention:** rejected and expired drafts, with their posts, AI logs and media files, are deleted after 90 days. That keeps stored data well under 1 GiB (about 20 KB per draft).
- **Link-page rebuild:** after a publishing run that published something, after a manual link copy, after a change to bio settings, and after the daily search (for fresh prices).
- **Link-page item list on disk:** each person's page items (the 100 newest per platform page) are kept in `/data/bio/<uid>.json` on the server (in the app's private data folder, not the public page folder), not in Firestore. A new post is added to the file, and the daily search's fresh prices are applied to it, so rebuilding reads nothing from Firestore. If the file is missing, it's rebuilt once from the posts (~200 reads).
- **Sample data per person:**
  - A person without Shopee keys runs on the fixture connector. They get sample products and drafts to try the hub, and their posts are always dry runs, whatever `PUBLISH_ENABLED` says.
  - Posts and products with program `fixture` never appear on a link page.
  - When the person saves real Shopee keys, their fixture products, drafts and posts are deleted in one batch.
  - Earnings keep the `include_fixture` option.
- **OAuth callbacks:** Instagram, TikTok, YouTube and Pinterest look up `oauthStates/{state}` and require its uid to match the signed-in session.

### Link pages (our Linktree)
- `achados.fiders.com.br/<handle>/` is for the Instagram bio. `/<handle>/video/` is for TikTok and YouTube. Same layout, but each platform's posts carry their own tracked links.
- **Header:** profile photo (uploaded, served from `/<handle>/avatar.<ext>`), title, subtitle, social icons (Instagram, TikTok, YouTube, Pinterest, Telegram, WhatsApp), and up to 5 custom links. Below that sits the product shop as today: cards with number, price, "new" badge and niche filter, the 100 newest.
- **Shared pages:** one privacy page (`/privacidade/`) and one terms page (`/termos/`) for the whole site. Thiago, who runs it, is named as the person responsible for the data, and each person's page links to them. The privacy page now also covers Google Analytics and the consent choice.
- **Bare domain:** `achados.fiders.com.br/` redirects to the handle in the server setting `BIO_DEFAULT_HANDLE` (Thiago's) with a static meta refresh. `/video/` does the same.
- **Handle rules:** lowercase `a-z0-9-`, 3–30 characters, unique. Reserved words: `video`, `assets`, `m`, `privacidade`, `termos`, `api`, `admin`. Changing a handle moves the folder and leaves a redirect at the old one for 30 days.
- **Static output:** pages stay static files, written atomically. They still never call the hub.

### Analytics, performance and push
- **Firebase setup (Thiago, in the console, because it involves accepting Google Analytics terms):** link a Google Analytics 4 property to the project, and register two web apps, "hub" and "achados".
- **Link pages:**
  - A self-hosted script (`/assets/consent.js`) shows a short consent banner (Aceitar / Recusar) and remembers the choice in localStorage.
  - Only after "Aceitar" does it load `gtag.js` with the "achados" measurement ID. It then sends `page_view` (with handle and platform) and `select_item` on product clicks (handle, platform, card number, niche).
  - The CSP follows Google's published allow-list for GA4 and nothing more:
    - `script-src 'self' https://*.googletagmanager.com`
    - `img-src` and `connect-src`: `https://*.google-analytics.com https://*.analytics.google.com https://*.googletagmanager.com`
  - Before turning it on, it's checked in a browser for CSP errors.
  - The result is clicks per product, per person and per platform, as Linktree offers.
- **Hub:**
  - Firebase Analytics (page views, sign-ins) and Performance Monitoring (page load times). Performance Monitoring goes in only if it's still supported for websites when we build. If not, it's dropped.
  - Since the hub is Tailnet-only with three users, its analytics is light.
- **Push alerts:**
  - The hub asks permission from a button in Ajustes, not on first load.
  - It registers `firebase-messaging-sw.js` and stores the token in `users/{uid}/devices`.
  - The server sends a push through the Admin SDK when new drafts are ready for review (one alert per search run) and when a job fails.
  - Stale tokens are removed when FCM rejects them.
  - Needs a Web Push (VAPID) key from the console.

### Local runs and tests
- **Local runs:**
  - `firebase.json` defines the Auth and Firestore emulators. Local runs use project `demo-fid-affiliate-hub`, which needs no credentials and can't reach the real project.
  - The dev compose file gets an emulator service (Node and Java 21).
  - The backend picks the emulators up from `FIREBASE_AUTH_EMULATOR_HOST` and `FIRESTORE_EMULATOR_HOST`.
  - The login screen shows a "Usuário de teste" button only while the emulators are in use, as in my-bank. Its test emails are in the dev allow-list.
- **Backend tests:**
  - Run against the Firestore emulator: `firebase emulators:exec --only auth,firestore --project demo-fid-affiliate-hub "pytest -q"`.
  - A fixture wipes the emulator between tests through its REST reset endpoint.
  - The 290 tests are ported to the store API, and the external-service mocks stay as they are.
  - New tests cover:
    - person A can't read B's drafts, posts, media or settings;
    - sign-ins from emails outside the allow-list are refused;
    - a forged or mismatched OAuth state is refused;
    - handles stay unique;
    - quality-first search keeps only the top N;
    - the link page is rebuilt only after a change.
- **Frontend tests:** stay on vitest with the Firebase SDK mocked.
- **CI:** `deploy.yml` installs Java and `firebase-tools` and runs the backend tests under `emulators:exec`.
- **Rules and indexes:**
  - `firestore.rules` and `firestore.indexes.json` live in the repo. The emulator doesn't enforce composite indexes, so every composite query must have its entry in the indexes file.
  - Each phase deploys them with `firebase deploy --only firestore --project fid-affiliate-hub` from the CLI (already signed in on Thiago's machine), before the app deploy. CI gets no Google credentials.

### Dependencies (need Thiago's OK)
- Backend: `firebase-admin` (Auth, Firestore, Messaging). It replaces `sqlalchemy` and `alembic`, which are removed.
- Frontend: `firebase` (the JS SDK, modular imports for auth, analytics, performance and messaging).

## Rollout
Each phase ships to `main` and deploys on its own.

1. **Foundation:**
   - Firestore database (`southamerica-east1`), security rules, emulators and the test setup.
   - The store layer, with everything moved to per-person data.
   - Firebase sign-in and sessions.
   - Thiago becomes the first user. His current settings are recreated, and integrations are connected again.
   - Until phase 3, the link page keeps today's single-person layout at `/` and `/video/`, written from the `BIO_DEFAULT_HANDLE` person's data.
2. **Per-person integrations:** Shopee keys, the Telegram channel, Pinterest OAuth and the board picker, all in Ajustes. Per-person schedules.
3. **Link pages:** handles, profile header, shared privacy and terms pages, root redirect, consent and Analytics on the pages.
4. **Hub extras:** Analytics, Performance Monitoring, push alerts.
5. **Onboarding:** add the wife's and brother's emails to `ALLOWED_EMAILS`, invite them to Tailscale, and add them as testers where each platform requires it (Instagram tester, TikTok target user, Pinterest if Trial requires it). They each run through first sign-in.

## Left to the builder
- Collection and field naming details beyond the table, and the store module's function signatures.
- The consent banner's wording and look. It follows the link page's existing design.
- Retention job details (30-day cleanup of `jobRuns` and `llmCalls`).
- How the scheduler adds or removes a person's jobs when they sign up or change schedules.
