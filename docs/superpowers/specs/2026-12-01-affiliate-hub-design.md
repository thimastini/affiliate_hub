---
title: Affiliate Hub - design
description: Design for the first version of the affiliate hub. Scheduled jobs automate the Shopee-first pipeline, and a Vite + React dashboard shows jobs, content and earnings from every program that has an API.
tags: [design, spec, architecture, fastapi, react, vite, tailwind, sqlite, shopee, telegram]
status: approved
last_verified: 2026-12-01
---

# Affiliate Hub: design

## Intent

The owner runs a **faceless affiliate operation in Brazil**, full-time. Shopee BR comes first, and Mercado Livre, Amazon and others follow later (research in `docs/00`–`07`). The hub has two halves:

1. **Scheduled jobs** that do the repetitive work: find products, create tracked affiliate links, draft posts, publish approved posts, and pull earnings back.
2. **One dashboard** that brings all of this together, so the owner doesn't have to log into each affiliate platform separately.

**Owner's rule:** the dashboard only covers what can be automated. Programs join the earnings view **only if they offer an API**. No CSV imports.

## Goals (version 1)

1. **Ingest Shopee offers** daily through the Shopee Affiliate Open API (`productOfferV2`), per configured niche keyword.
2. **Score products** (sales, rating, commission, price-band fit) and keep a ranked shortlist.
3. **Create affiliate short links** (`generateShortLink`) with **one sub-ID per post** for attribution.
4. **Generate deal-post drafts** (text + product image URL) from templates. Every draft has the **disclosure line** and a **dated price**.
5. **Approval queue:** nothing is published until the owner approves it in the dashboard. Drafts can be edited or rejected.
6. **Publish approved drafts to a Telegram channel** on a schedule, respecting rate limits.
7. **Import Shopee conversions** nightly (`conversionReport`) and attribute them to posts by sub-ID.
8. **Dashboard** pages:
   - **Overview:** earnings by program, channel and day; top posts and products
   - **Products:** shortlist, filters, pin or exclude a product
   - **Drafts:** approve, edit or reject
   - **Posts:** what went out, where, its sub-ID and earnings
   - **Jobs:** schedule, last runs, status, logs, "run now"
   - **Settings:** niches/keywords, schedules, connector status

## Non-goals (version 1)

- CSV or manual earnings imports (owner's decision).
- Pinterest, Instagram, TikTok and YouTube publishing. These come later, after each platform's app review (see `docs/07`). The data model and publisher interface must allow them.
- Pin and video rendering. Planned for version 2.
- LLM-written captions. Version 1 uses templates.
- Multiple users or roles.

## Anti-goals (failure even if it "works")

- Any post published **without the disclosure line**, or without owner approval.
- Spam-like bursts (many posts at once, duplicate posts).
- Scraping marketplace sites, or using unofficial WhatsApp libraries.
- Secrets (App Secret, bot token) committed to git.

## Constraints

- **Shopee Open API** endpoint is `https://open-api.affiliate.shopee.com.br/graphql`. The signature format comes from community SDKs (SHA-256 over `AppId + Timestamp + Payload + Secret`) and is **not yet confirmed** against the official doc. Isolate it in one function and check it on the first live call.
- The owner may not have API keys yet, so the app must **run end to end without them** using a fixture connector.
- Telegram Bot API limits: about 20 messages/min per group, about 1 message/s per chat.
- Single user, one VPS. SQLite is enough.
- Repo rules (AGENTS.md): work on `main`, and commit and push every change.

## Approaches considered

| Approach | Trade-off | Decision |
|---|---|---|
| A1. FastAPI + server-rendered HTMX + Tailwind | One language, least machinery, plainer interface | Not chosen |
| **A2. FastAPI JSON API + Vite/React/TypeScript SPA + Tailwind** | Richer, app-like dashboard and a clean API, at the cost of a second toolchain (Node) | **Chosen by the owner** |
| B. Next.js + Node worker + Postgres | Single language, but weaker Python-side libraries and more ops | Rejected |
| C. Python jobs + Metabase | Least chart code, but can't run the approval workflow | Rejected |

## Architecture

```
affiliate_hub/
  backend/                 Python 3.12, managed with uv
    app/
      main.py              FastAPI app; serves /api and the built SPA
      config.py            pydantic-settings, reads .env
      db.py, models.py     SQLAlchemy 2 + SQLite; Alembic migrations
      connectors/
        base.py            AffiliateProgram protocol
        shopee.py          Open API client (signing, offers, links, conversions)
        fixture.py         offline fake used when no keys are set
      publishers/
        base.py            Publisher protocol
        telegram.py        Bot API sendPhoto/sendMessage to a channel
      jobs/                ingest, score, draft, publish, import_conversions
      scheduler.py         APScheduler (in-process), job_runs logging
      api/                 routers: overview, products, drafts, posts, jobs, settings
    tests/                 pytest
  frontend/                Vite + React + TypeScript + Tailwind
    src/pages/             Overview, Products, Drafts, Posts, Jobs, Settings
    src/api/               typed fetch client + TanStack Query hooks
  .env.example             all required variables, no values
```

- **One process in production:** FastAPI serves the built SPA (`frontend/dist`) and `/api`, and runs APScheduler. In development, Vite's dev server proxies `/api` to FastAPI.
- **Connector protocol** (one per affiliate program):
  - `fetch_offers(keyword, page) -> list[Offer]`
  - `make_link(product_url, sub_ids) -> str`
  - `fetch_conversions(since) -> list[Conversion]`

  Mercado Livre and Amazon plug in here **only** if they expose APIs.
- **Publisher protocol** (one per channel): `publish(draft) -> external_post_id`. Telegram is first. Pinterest, Instagram and others come later.
- **The disclosure line and dated price are injected by the publisher at send time** and can't be turned off. Drafts show a preview.

## Data model

| Table | Key fields |
|---|---|
| `programs` | id, name (shopee, mercado_livre, amazon), enabled, connector |
| `niches` | id, name, keywords (list), enabled |
| `products` | id, program_id, external_id, title, url, image_url, price, rating, sales, shop_name, niche_id, pinned, excluded, updated_at |
| `offers` | id, product_id, commission_rate, extra_commission_rate, seen_at |
| `drafts` | id, product_id, channel, text, image_url, status (pending/approved/rejected/published/expired), scheduled_for, created_at |
| `posts` | id, draft_id, channel, external_post_id, sub_id, link, published_at |
| `conversions` | id, program_id, external_order_id, sub_id, order_value, commission, status, ordered_at |
| `job_runs` | id, job_name, started_at, finished_at, status, message |

Earnings come from `conversions` joined to `posts` on `sub_id`, then grouped by program, channel, product and day.

## Jobs (default schedule, editable in Settings)

| Job | When | Does |
|---|---|---|
| `ingest_offers` | daily 06:00 | Each enabled niche × keyword → `productOfferV2` pages → upsert products and offers |
| `score_products` | after ingest | Score = f(sales, rating, commission, price in R$ 20–80 band). Keeps the top N per niche. |
| `build_drafts` | daily 07:00 | Top unposted products → drafts with links and sub-IDs, status `pending` |
| `publish_due` | every 5 min | Approved drafts with `scheduled_for <= now` → publisher. Max 1 post per channel per run. |
| `import_conversions` | daily 03:00 | `conversionReport` since last run → upsert conversions |

Every run writes to `job_runs`. Failures show on the dashboard and don't crash the scheduler.

## Decided by the owner

- Both halves: scheduled jobs + one dashboard.
- Dashboard limited to automatable data, meaning API-based programs only, with no CSV imports.
- Stack: Vite + React (A2) with Tailwind.

## My calls (correctable)

- Python 3.12 + **uv**; FastAPI, SQLAlchemy 2, Alembic, APScheduler, httpx, pydantic-settings, pytest.
- Frontend: React Router, TanStack Query, Recharts for charts.
- SQLite file at `backend/data/hub.db`, git-ignored.
- Templates (not an LLM) for captions in version 1.
- Telegram is the first publisher because it's the only channel that needs no app review.
- A fixture connector keeps the whole flow usable before Shopee keys exist.

## Deployment (decided by the owner: own VPS + manually triggered CI)

The hub runs on the owner's VPS (Hostinger, São Paulo; see `C:\source\repos\droplets\DROPLET_SETUP.md`) as an **external app**, the same way as `my-bank`:

- **Packaging:** a multi-stage `Dockerfile`. A Node stage builds `frontend/dist`, and a Python stage runs uvicorn serving the API and the SPA with APScheduler in-process. A `docker-compose.yml` in this repo has one service on its own network, **bound to loopback `127.0.0.1:15177`** (next free port after 15173–15176), with `TZ=America/Sao_Paulo`. A **persistent volume** holds the SQLite DB, which survives release worktrees. Secrets come from `/opt/apps/affiliate_hub/.env` (never committed).
- **Health:** `GET /api/health` returns DB reachable + scheduler running. Registered as `APP_HEALTH_URL=http://127.0.0.1:15177/api/health`.
- **Access:** `affiliate.fiders.com.br`, **Tailnet-only** through a Caddy snippet in `droplets/control-center/sites/`. The Tailnet gate is the access control, so **no login screen in version 1**.
- **Droplets side** (changes in the `droplets` repo): `ops/apps/affiliate_hub.env` manifest, Caddy site snippet, Homepage entry, a clone at `/opt/apps/affiliate_hub` with a read-only deploy key, then `docker-update.sh --init-app affiliate_hub /opt/apps/affiliate_hub`. The updater then builds a release worktree per new commit, health-checks it, and rolls back on failure.
- **CI (GitHub free tier):** `.github/workflows/deploy.yml`, **`workflow_dispatch` only**, copied from `my-bank`'s pattern:
  1. Run the backend tests (pytest) and the frontend build. Stop if either fails.
  2. Join the Tailnet with an ephemeral `tag:ci` pre-auth key.
  3. SSH as the restricted `deploy` user, whose forced command is `ops/ci-deploy.sh`, which runs the updater.

  It needs a `production` environment with `TS_AUTHKEY`, `DEPLOY_SSH_KEY` and `DEPLOY_KNOWN_HOSTS`.
- **Note:** the nightly updater timer also deploys new commits on `main` automatically. Since AGENTS.md says every change is pushed to `main`, **every push reaches production by the next night**, even without running the workflow. The health check and rollback are the safety net.
- **Setup I do over SSH** (Tailnet, per the droplets guide): deploy key, clone, `.env`, first build, `--init-app`. Secrets (Shopee keys, bot token) are typed into `.env` by the owner or copied host-to-host, never through chat.

## Behaviour details (my calls, from the builder check)

- **Scheduling posts:** approving a draft auto-assigns the **next free slot**: one post per channel every 60 min, between 08:00 and 22:00 America/Sao_Paulo (editable in Settings). The owner can override the time when approving. `publish_due` never sends more than 1 post per channel per run, so there are no catch-up bursts.
- **Links and sub-IDs are created at publish time,** not at draft time. Rejected or edited drafts waste nothing. `sub_id = <channel>-<post_id>` (e.g. `tg-142`) is stored with `link` on `posts`. If `conversionReport` doesn't return the sub-IDs (unverified), conversions are still stored with `sub_id = NULL` and shown as **"unattributed"**, so totals by program stay correct.
- **Disclosure line** (fixed, pt-BR, injected first): `📢 Publi · link de afiliado: posso ganhar comissão se você comprar. O preço é o mesmo pra você.`
- **Price stamp:** `R$ 29,90 (preço visto em 01/12)`, using the offer's `seen_at` date. Approved drafts **older than 48 h expire** (status `expired`) and must be rebuilt, so stale prices never go out.
- **Telegram:** one channel in version 1. Bot token and channel ID come from `.env`. Messages use HTML parse mode with escaped titles. `channel` stays a plain string (`telegram`).
- **Fixture mode:** with no Shopee keys, the fixture connector is used, every row it creates is tied to a `fixture` program, and the Telegram publisher is a **dry run** (it logs instead of sending) unless `PUBLISH_ENABLED=true`. Fixture data is excluded from earnings by default.

## Left to the builder

Score weights, page layouts, component structure, error-retry policy (simple exponential backoff), test fixtures.
