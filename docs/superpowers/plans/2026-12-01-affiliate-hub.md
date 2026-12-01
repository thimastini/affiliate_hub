# Affiliate Hub Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build version 1 of the affiliate hub: scheduled jobs that ingest Shopee offers, score products, draft, approve and publish deal posts to Telegram, import conversions, plus a Vite/React dashboard over all of it, deployed to the VPS.

**Architecture:** One Python process (FastAPI + in-process APScheduler + SQLite through SQLAlchemy) serves `/api` and the built React SPA. Affiliate programs plug in through a `Connector` protocol (Shopee + an offline fixture), and channels through a `Publisher` protocol (Telegram). Deployed as a Docker "external app" on the droplets VPS, behind Caddy, Tailnet-only, with a manually triggered GitHub Actions deploy.

**Tech Stack:** Python 3.12, uv, FastAPI, SQLAlchemy 2, Alembic, APScheduler 3.x, httpx, pydantic-settings, pytest · Node 24, Vite, React 19, TypeScript, Tailwind CSS 4, React Router, TanStack Query, Recharts, Vitest · Docker, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-01-affiliate-hub-design.md` (approved). Background: `docs/07-automation-and-apis.md`.

## Global Constraints

- Repo rules (AGENTS.md): work on `main`, and **commit and push after every task** without asking. Never commit secrets.
- Nothing is published without owner approval. The publisher **always** prepends this exact line: `📢 Publi · link de afiliado: posso ganhar comissão se você comprar. O preço é o mesmo pra você.`
- Price stamp format: `R$ 29,90 (preço visto em 01/12)`. The date is the offer's `seen_at` in America/Sao_Paulo.
- Approved drafts older than **48 h** become `expired`. Publish slots are **every 60 min, 08:00–22:00 America/Sao_Paulo**, and `publish_due` sends **max 1 post per channel per run**.
- `sub_id = "<channel_code>-<post_id>"`, e.g. `tg-142`. It's sent to Shopee as two sub-ID values `["tg", "142"]`. Links are created at publish time.
- Store all datetimes as **UTC-aware**. Convert to America/Sao_Paulo only for slots, stamps and display.
- Shopee endpoint: `https://open-api.affiliate.shopee.com.br/graphql`. Auth header: `SHA256 Credential={app_id}, Timestamp={ts}, Signature={sha256_hex(app_id + ts + payload + secret)}` (**unverified**, isolated in one function).
- With no Shopee keys, use the `fixture` connector. The Telegram publisher only sends when `PUBLISH_ENABLED=true`, and is a dry run otherwise. Earnings exclude the `fixture` program by default.
- Production: container listens on loopback **`127.0.0.1:15177`**, health at `GET /api/health`, domain **`affiliate.fiders.com.br`** (Tailnet-only), `TZ=America/Sao_Paulo`. Compose project and service are both named `affiliate_hub`, so the container is `affiliate_hub-affiliate_hub-1` (matches the Homepage card).
- CI: `workflow_dispatch` only (GitHub free tier).
- No scraping and no unofficial WhatsApp libraries.
- **Everything runs in Docker, development included** (owner's decision). The only host requirement is Docker. Production is one container (Task 11). Development uses `docker-compose.dev.yml` (Task 1). CI uses GitHub's runners directly with uv/Node, which is faster and needs no Docker-in-Docker.

## Running commands (applies to every task)

`docker-compose.dev.yml` (created in Task 1) has two services:

- **`backend`:**
  - Image `ghcr.io/astral-sh/uv:python3.12-bookworm-slim`. Bind-mount `./backend:/app`, `working_dir: /app`.
  - Environment: `UV_PROJECT_ENVIRONMENT=/venv`, `UV_LINK_MODE=copy`, `WATCHFILES_FORCE_POLLING=true`, `TZ=America/Sao_Paulo`.
  - Named volumes `backend_venv:/venv` and `uv_cache:/root/.cache/uv`. `env_file: .env` (optional, `required: false`).
  - Port `127.0.0.1:8000:8000`.
  - Command: `uv run uvicorn app.main:create_app --factory --host 0.0.0.0 --port 8000 --reload`.
- **`frontend`:**
  - Image `node:24-slim`. Bind-mount `./frontend:/app`, `working_dir: /app`.
  - Named volume `frontend_node_modules:/app/node_modules`.
  - Environment: `API_PROXY_TARGET=http://backend:8000`, `CHOKIDAR_USEPOLLING=true`.
  - Port `127.0.0.1:5173:5173`.
  - Command: `npm run dev -- --host 0.0.0.0`. `depends_on: backend`.

Command translation used by every step below:
- `uv …` means `docker compose -f docker-compose.dev.yml run --rm backend uv …`
- `npm …` / `npx …` means `docker compose -f docker-compose.dev.yml run --rm frontend npm …`
- Dev servers: `docker compose -f docker-compose.dev.yml up`, then the dashboard is at `http://localhost:5173`.

Polling env vars are there because bind mounts from Windows don't deliver file events. `vite.config.ts` reads `API_PROXY_TARGET` (default `http://127.0.0.1:8000`) and sets `server.watch.usePolling` when `CHOKIDAR_USEPOLLING` is set.

## Review Focus

1. **Product titles with `<`, `&`, quotes or emoji** must not break Telegram HTML parse mode. Escape them (test in Task 5).
2. **Shopee API errors and rate limits (error 10030) mid-ingest:** the job run is recorded as `failed` with the message, rows already stored are kept, and the scheduler keeps running (tests in Tasks 3 and 7).
3. **Restart after the server was down for hours:** there's no burst. Each job runs at most once on start (coalesce), and `publish_due` still sends ≤1 per channel per run (tests in Tasks 6 and 7).
4. **The same product found by several keywords or niches** is one `products` row (upsert on `(program_id, external_id)`), and offers are appended (test in Task 4).
5. **Conversions with an unknown or missing sub-ID, and fixture data,** appear as "unattributed" or are excluded, and program totals stay correct (test in Task 6).

---

## File structure

```
backend/
  pyproject.toml, uv.lock, alembic.ini
  app/
    main.py            create_app(): routers, SPA static mount, scheduler lifespan
    config.py          Settings (pydantic-settings)
    db.py              engine, SessionLocal, get_session()
    models.py          ORM models (spec data model + settings table)
    timeutil.py        now_utc(), to_sp(), SP = ZoneInfo("America/Sao_Paulo")
    connectors/        base.py (Connector, Offer, Conversion), shopee.py, fixture.py, registry.py
    publishers/        base.py (Publisher), telegram.py
    services/          scoring.py, drafts.py (render + slots + expiry), earnings.py
    jobs/              ingest.py, drafting.py, publishing.py, conversions.py
    scheduler.py       build_scheduler(), run_job(), JOBS registry
    api/               health.py, overview.py, products.py, drafts.py, posts.py, jobs.py, settings.py
  migrations/          Alembic
  tests/               conftest.py + one test file per module
frontend/
  package.json, vite.config.ts, index.html
  src/main.tsx, App.tsx, api/client.ts, api/hooks.ts, lib/format.ts
  src/pages/ Overview.tsx Products.tsx Drafts.tsx Posts.tsx Jobs.tsx Settings.tsx
Dockerfile, docker-compose.yml, .dockerignore, .env.example, .gitignore
.github/workflows/deploy.yml
```

---

### Task 1: Backend scaffold, config, DB and models

**Files:**
- Create: `backend/pyproject.toml`, `backend/app/{__init__,config,db,models,timeutil,main}.py`, `backend/app/api/health.py`, `backend/alembic.ini`, `backend/migrations/` (initial revision), `backend/tests/{conftest,test_health,test_models}.py`, root `.gitignore`, `.env.example`

**Interfaces:**
- Produces:
  - `Settings` with fields: `database_url: str = "sqlite:///./data/hub.db"`, `shopee_app_id: str | None`, `shopee_app_secret: str | None`, `telegram_bot_token: str | None`, `telegram_channel_id: str | None`, `publish_enabled: bool = False`, `scheduler_enabled: bool = True`. Plus `get_settings()`.
  - `get_session()` (FastAPI dependency) and `SessionLocal`.
  - `now_utc() -> datetime`, `to_sp(dt) -> datetime`, `SP`.
  - Models: `Program, Niche, Product, Offer, Draft, Post, Conversion, JobRun, Setting(key: str PK, value: JSON)`, with fields exactly as in the spec's data model. `Niche.keywords` is JSON (list[str]). `Product` has a unique constraint on `(program_id, external_id)`. `Draft.status` is one of `pending|approved|rejected|published|expired`. `Conversion` has a unique constraint on `(program_id, external_order_id, sub_id)`.
  - `create_app(*, start_scheduler: bool = True) -> FastAPI` with `GET /api/health` → `{"status":"ok","db":bool,"scheduler":bool}`.

- [ ] **Step 1:** Create `docker-compose.dev.yml` exactly as described in "Running commands" (the frontend service can be added in Task 9). Run `docker compose -f docker-compose.dev.yml run --rm backend uv init --app --python 3.12 --name affiliate-hub .` (it runs inside `/app` = `backend/`). Add deps: `uv add fastapi "uvicorn[standard]" sqlalchemy alembic "apscheduler<4" httpx pydantic-settings` and `uv add --dev pytest`. Root `.gitignore`: `.env`, `backend/data/`, `**/__pycache__/`, `.venv/`, `frontend/node_modules/`, `frontend/dist/`. `.env.example` lists every Settings field with empty values.
- [ ] **Step 2: Write failing tests.** In `conftest.py`, a fixture `session` gives an in-memory SQLite session with `Base.metadata.create_all`, and a fixture `client` gives `TestClient(create_app(start_scheduler=False))` with `get_session` overridden.
  - `test_health_ok`: status 200, `body["db"] is True`, `body["scheduler"] is False`.
  - `test_product_unique_per_program`: inserting two `Product(program_id=1, external_id="123")` raises `IntegrityError`.
- [ ] **Step 3:** Run `uv run pytest -q`. Expected: FAIL (import errors).
- [ ] **Step 4:** Implement the modules above. Seed function `seed_defaults(session)` inserts the `shopee` and `fixture` programs and one niche `Casa e cozinha` with keywords `["organizador cozinha", "organizador gaveta", "utensílios cozinha"]` if missing. `create_app` calls it on startup.
- [ ] **Step 5:** `uv run alembic revision --autogenerate -m "initial"` then `uv run alembic upgrade head` against a temporary DB. Expected: tables created, no errors. `create_app` runs `alembic upgrade head` on startup (programmatic `command.upgrade`).
- [ ] **Step 6:** Run `uv run pytest -q`. Expected: PASS.
- [ ] **Step 7:** Commit `feat: backend scaffold, models and health endpoint` and push.

### Task 2: Connector protocol and fixture connector

**Files:** Create `backend/app/connectors/{__init__,base,fixture,registry}.py`, `backend/tests/test_fixture_connector.py`

**Interfaces:**
- Produces:
  - `@dataclass Offer(external_id: str, title: str, url: str, image_url: str, price: Decimal, rating: float, sales: int, shop_name: str, commission_rate: Decimal, extra_commission_rate: Decimal)`
  - `@dataclass Conversion(external_order_id: str, sub_id: str | None, order_value: Decimal, commission: Decimal, status: str, ordered_at: datetime)`
  - `class Connector(Protocol)`:
    - `program: str`
    - `fetch_offers(self, keyword: str, page: int) -> tuple[list[Offer], bool]` (bool = has next page)
    - `make_link(self, product_url: str, sub_ids: list[str]) -> str`
    - `fetch_conversions(self, since: datetime, until: datetime) -> list[Conversion]`
  - `get_connector(settings) -> Connector` returns `ShopeeConnector` when both Shopee keys are set, otherwise `FixtureConnector`.

- [ ] **Step 1: Failing tests.**
  - `test_fixture_offers_deterministic`: same keyword → same 5 offers on page 1, `has_next` True on page 1 and False on page 2.
  - `test_fixture_link_contains_sub_ids`: `make_link(url, ["tg","7"])` contains `tg` and `7`.
  - `test_fixture_conversions_use_given_sub_ids_in_range`.
  - `test_registry_uses_fixture_without_keys`.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement. The fixture generates offers from a hash of the keyword: prices between R$ 9,90 and R$ 149,90, ratings 4.0–5.0, sales 10–20,000, an image placeholder URL. `program = "fixture"`.
- [ ] **Step 4:** Run. Expected: PASS. Commit `feat: connector protocol and fixture connector` and push.

### Task 3: Shopee Open API connector

**Files:** Create `backend/app/connectors/shopee.py`, `backend/tests/test_shopee_connector.py`

**Interfaces:**
- Consumes: `Offer`, `Conversion`, `Connector` (Task 2).
- Produces:
  - `sign(app_id: str, secret: str, payload: str, ts: int) -> str` returns the full Authorization header value.
  - `class ShopeeError(Exception)` with `code: int | None`.
  - `ShopeeConnector(app_id, secret, client: httpx.Client | None = None)`, `program = "shopee"`.

- [ ] **Step 1: Failing tests,** using `httpx.MockTransport`:
  - `test_sign_format`: equals `f"SHA256 Credential=a, Timestamp=1700000000, Signature={hashlib.sha256(b'a1700000000{\"q\":1}s').hexdigest()}"` for `sign("a","s",'{"q":1}',1700000000)`.
  - `test_fetch_offers_parses_nodes`: the mock returns `{"data":{"productOfferV2":{"nodes":[{...}],"pageInfo":{"hasNextPage":true}}}}` → one `Offer` with Decimal price and `commission_rate` from `commissionRate` (a string like `"0.05"`).
  - `test_request_is_signed`: the mock asserts the `Authorization` header starts with `SHA256 Credential=`, and the body is the exact payload that was signed.
  - `test_graphql_error_raises`: `{"errors":[{"message":"rate limit","extensions":{"code":10030}}]}` → `ShopeeError` with `code == 10030`.
  - `test_make_link`: `generateShortLink` with `subIds ["tg","142"]` returns `shortLink`.
  - `test_conversions_sub_id_from_utm_content`: `utmContent "tg-142"` → `sub_id "tg-142"`. Empty or missing → `None`.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement. The payload is a compact JSON string (`separators=(",",":")`) that is both signed and sent as the body. Queries and fields (verify against the official doc on first live call):
  - `productOfferV2(keyword, page, limit:50)` reading `itemId, productName, productLink, offerLink, imageUrl, priceMin, sales, ratingStar, shopName, commissionRate, sellerCommissionRate`
  - `generateShortLink(input:{originUrl, subIds})` reading `shortLink`
  - `conversionReport(purchaseTimeStart, purchaseTimeEnd, limit:500, scrollId)` reading `orders{orderId orderStatus items{itemTotalCommission actualAmount}} purchaseTime utmContent`, paging with `scrollId` until `hasNextPage` is false.

  Timeout 20 s. On HTTP 429 or code 10030, retry up to 3 times with exponential backoff (1, 2, 4 s; sleep injectable for tests), then raise.
- [ ] **Step 4:** Run. Expected: PASS. Commit `feat: Shopee Open API connector` and push.

### Task 4: Ingest and scoring

**Files:** Create `backend/app/services/scoring.py`, `backend/app/jobs/ingest.py`, `backend/tests/test_scoring.py`, `backend/tests/test_ingest.py`

**Interfaces:**
- Consumes: `get_connector`, `Offer`, models.
- Produces:
  - `score(price: Decimal, rating: float, sales: int, commission: Decimal) -> float`
  - `ingest_offers(session, connector, max_pages: int = 3) -> int` (products upserted)
  - `score_products(session, top_n: int = 30) -> None` (stores `Product.score`; add a `score: float | None` column and an Alembic revision)

- [ ] **Step 1: Failing tests.**
  - `test_score_prefers_price_band`: R$ 50 scores higher than R$ 200 when everything else is equal.
  - `test_score_monotonic_in_rating_sales_commission`.
  - `test_ingest_upserts_same_product_across_keywords`: the fixture returns the same `external_id` for two keywords → 1 product row, 2 offer rows.
  - `test_ingest_skips_disabled_niches`.
  - `test_ingest_keeps_rows_when_connector_fails_midway`: the connector raises on the 2nd keyword → products from the 1st are committed and the error propagates.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement. Score = `rating_norm*0.3 + log10(sales+1)/5*0.3 + min(commission_total/0.15,1)*0.3 + band*0.1`, where `band = 1 if 20 ≤ price ≤ 80 else 0.5 if price ≤ 150 else 0`. Commit per keyword. Skip products with `excluded=True` when ranking. `pinned=True` always ranks first.
- [ ] **Step 4:** Run. Expected: PASS. Commit `feat: offer ingestion and product scoring` and push.

### Task 5: Draft rendering, building, expiry

**Files:** Create `backend/app/services/drafts.py`, `backend/app/jobs/drafting.py`, `backend/tests/test_drafts.py`

**Interfaces:**
- Produces:
  - `DISCLOSURE: str` (the exact line from Global Constraints)
  - `format_brl(value: Decimal) -> str` (e.g. `R$ 1.234,50`)
  - `render_message(title: str, price: Decimal, seen_at: datetime, link: str) -> str` (Telegram HTML)
  - `build_drafts(session, per_niche: int = 5) -> int` (pending drafts created for top-scored products with no pending, approved or published draft in the last 14 days; `channel="telegram"`; `text` = title + benefit line template; `image_url` from the product)
  - `expire_stale_drafts(session, now: datetime) -> int`

- [ ] **Step 1: Failing tests.**
  - `test_render_starts_with_disclosure`: the first line equals `DISCLOSURE`.
  - `test_render_price_stamp`: Decimal `29.9` with seen_at `2026-12-01T15:00Z` contains `R$ 29,90 (preço visto em 01/12)`.
  - `test_render_escapes_html`: title `Kit <3 & "Top"` appears as `Kit &lt;3 &amp; &quot;Top&quot;`.
  - `test_build_drafts_no_duplicates`: running twice creates drafts only once.
  - `test_expire_only_approved_older_than_48h`: an approved draft from 49 h ago → expired, from 47 h ago → unchanged, a pending draft from 49 h ago → unchanged.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement. Use `html.escape(title, quote=True)`. The message layout is: disclosure line, blank line, `<b>{title}</b>`, price stamp, link.
- [ ] **Step 4:** Run. Expected: PASS. Commit `feat: draft rendering, building and expiry` and push.

### Task 6: Approval slots, publishing, Telegram, conversions, earnings

**Files:** Create `backend/app/publishers/{__init__,base,telegram}.py`, `backend/app/jobs/{publishing,conversions}.py`, `backend/app/services/earnings.py`; add `next_free_slot` and `approve_draft` to `services/drafts.py`; tests `test_slots.py`, `test_publishing.py`, `test_telegram.py`, `test_earnings.py`

**Interfaces:**
- Consumes: `render_message`, `Connector.make_link`, `Connector.fetch_conversions`.
- Produces:
  - `next_free_slot(session, channel: str, after: datetime) -> datetime` (UTC; on the hour, 08:00–22:00 SP, not taken by another approved draft on that channel)
  - `approve_draft(session, draft_id: int, when: datetime | None = None) -> Draft`
  - `class Publisher(Protocol)`: `channel: str`, `channel_code: str`, `publish(text: str, image_url: str | None) -> str`
  - `TelegramPublisher(token, chat_id, enabled: bool, client=None)`. Uses `sendPhoto` with the caption when there's an image, otherwise `sendMessage`, with `parse_mode="HTML"`. When `enabled=False`, it logs and returns `"dry-run-<uuid>"`.
  - `publish_due(session, connector, publishers: dict[str, Publisher], now) -> int`
  - `import_conversions(session, connector, now) -> int` (from the last successful run, or 30 days back; upsert)
  - `earnings(session, start: date, end: date, include_fixture: bool = False) -> dict` with keys `total`, `by_program`, `by_channel`, `by_day`, `top_posts`, `top_products`, `unattributed`

- [ ] **Step 1: Failing tests.**
  - `test_slot_skips_night`: after 22:30 SP → next day 08:00 SP.
  - `test_slot_skips_taken`: 10:00 taken → 11:00.
  - `test_publish_one_per_channel_per_run`: 3 due approved drafts → 1 published, 2 still approved.
  - `test_publish_creates_post_with_sub_id`: the post's `sub_id == f"tg-{post.id}"`, `make_link` was called with `["tg", str(post.id)]`, and the draft's status is `published`.
  - `test_publish_skips_future_and_unapproved`.
  - `test_telegram_dry_run_makes_no_http_call`.
  - `test_telegram_sends_html_caption` (MockTransport asserts `parse_mode=HTML`).
  - `test_earnings_attributes_by_sub_id_and_counts_unattributed`.
  - `test_earnings_excludes_fixture_by_default`.
  - `test_import_conversions_upsert_idempotent`.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement. `publish_due` first calls `expire_stale_drafts`. Per channel, it takes the oldest approved draft with `scheduled_for <= now`, creates the `Post` row to get its id, makes the link, renders, publishes, then stores `external_post_id` and `link`. If publishing fails, roll back that post and leave the draft approved.
- [ ] **Step 4:** Run. Expected: PASS. Commit `feat: slots, Telegram publishing, conversions and earnings` and push.

### Task 7: Scheduler and job runs

**Files:** Create `backend/app/scheduler.py`, `backend/tests/test_scheduler.py`; modify `app/main.py` (lifespan starts the scheduler when `settings.scheduler_enabled and start_scheduler`)

**Interfaces:**
- Produces:
  - `JOBS: dict[str, JobSpec]`, where `JobSpec(name, func, default_cron)`, with defaults:

    | Job | Default cron |
    |---|---|
    | `ingest_offers` | `0 6 * * *` (then runs `score_products` in the same run) |
    | `build_drafts` | `0 7 * * *` |
    | `publish_due` | `*/5 * * * *` |
    | `import_conversions` | `0 3 * * *` |

    Crons are overridable through the `Setting` key `schedules`.
  - `run_job(name: str) -> JobRun` opens its own session, records `running` → `success|failed` with a message, and never raises.
  - `build_scheduler() -> BackgroundScheduler` with timezone America/Sao_Paulo, `coalesce=True`, `max_instances=1`, `misfire_grace_time=3600`.
  - `reschedule(name, cron)`.

- [ ] **Step 1: Failing tests.**
  - `test_run_job_records_success`.
  - `test_run_job_records_failure_message_and_does_not_raise` (job raises `ShopeeError("rate limit", 10030)` → `JobRun.status=="failed"` and the message contains `10030`).
  - `test_scheduler_job_defaults` (4 jobs registered with the crons above and `coalesce=True`).
  - `test_reschedule_updates_trigger`.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run. Expected: PASS. Commit `feat: scheduler with job run logging` and push.

### Task 8: REST API

**Files:** Create `backend/app/api/{overview,products,drafts,posts,jobs,settings}.py`, register them in `main.py`, `backend/tests/test_api.py`

**Interfaces (all JSON, prefix `/api`):**

| Method + path | Behaviour |
|---|---|
| `GET /overview?start&end&include_fixture` | `earnings(...)` result |
| `GET /products?niche_id&q&sort=score&limit=50&offset` | List with latest offer |
| `PATCH /products/{id}` | `{pinned?, excluded?}` |
| `GET /drafts?status` | List |
| `PATCH /drafts/{id}` | `{text?, scheduled_for?}`, only while `pending` or `approved` |
| `POST /drafts/{id}/approve` | `{scheduled_for?}` → uses `approve_draft` |
| `POST /drafts/{id}/reject` | Rejects the draft |
| `GET /drafts/{id}/preview` | `{html}` = `render_message` with link placeholder `https://s.shopee.com.br/…` |
| `GET /posts?limit&offset` | Each post with its attributed commission |
| `GET /jobs` | Each job: `{name, cron, next_run, last_run}` |
| `GET /jobs/{name}/runs?limit=20` | Recent runs |
| `POST /jobs/{name}/run` | Runs in a background thread and returns 202 |
| `GET /settings` | Niches, schedules, posting window, connector status `{shopee: configured|fixture, telegram: configured|missing, publish_enabled}` |
| `PUT /settings/niches` | Upsert a list |
| `PUT /settings/schedules` | Validates cron, then calls `reschedule` |
| `PUT /settings/posting-window` | `{start_hour, end_hour, interval_minutes}`, stored in the `Setting` key `posting_window` (default `{8, 22, 60}`) and read by `next_free_slot` |

Secrets are **never** returned.

- [ ] **Step 1: Failing tests,** one per route group:
  - `test_approve_assigns_slot`
  - `test_cannot_edit_published_draft` (409)
  - `test_settings_never_returns_secrets` (the response body contains no secret value from settings)
  - `test_invalid_cron_rejected` (422)
  - `test_run_job_returns_202`
  - `test_overview_shape`
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement with Pydantic response models.
- [ ] **Step 4:** Run. Expected: PASS. Commit `feat: REST API for dashboard` and push.

### Task 9: Frontend scaffold, Overview and Jobs pages

**Files:** Create `frontend/` (Vite React-TS template), `src/api/{client,hooks}.ts`, `src/lib/format.ts`, `src/lib/format.test.ts`, `src/App.tsx` (layout + routes), `src/pages/{Overview,Jobs}.tsx`

**Interfaces:**
- Consumes: the Task 8 API.
- Produces: typed `api.get/post/patch/put`, TanStack Query hooks `useOverview, useProducts, useDrafts, usePosts, useJobs, useJobRuns, useSettings` plus mutations, `formatBRL(n)`, `formatDateSP(iso)`.

- [ ] **Step 1:** Add the `frontend` service to `docker-compose.dev.yml`. Scaffold with a one-off container from the repo root: `docker run --rm -v "${PWD}:/w" -w /w node:24-slim npm create vite@latest frontend -- --template react-ts`. Then `npm install` (through the dev service). Add `tailwindcss @tailwindcss/vite react-router @tanstack/react-query recharts` and dev `vitest`. In `vite.config.ts`, proxy `/api` → `process.env.API_PROXY_TARGET ?? "http://127.0.0.1:8000"`, with polling as described in "Running commands".
- [ ] **Step 2: Failing test** `format.test.ts`: `formatBRL(1234.5) === "R$ 1.234,50"`, and `formatDateSP("2026-12-01T15:00:00Z")` contains `01/12 12:00`.
- [ ] **Step 3:** Run `npm test -- --run`. Expected: FAIL. Implement with `Intl.NumberFormat("pt-BR",{style:"currency",currency:"BRL"})` and `timeZone:"America/Sao_Paulo"`. Expected: PASS.
- [ ] **Step 4:** Layout with a left nav (Overview, Products, Drafts, Posts, Jobs, Settings).
  - **Overview:** KPI tiles (total commission, posts, unattributed), commission-by-day line chart (Recharts), tables for by program, by channel, top posts and top products, a date-range picker (last 7, 30 or 90 days), and a "show fixture data" toggle.
  - **Jobs:** a table of jobs (cron, next run, last status badge), "Run now", and an expandable recent-runs list with messages. Poll every 10 s.
- [ ] **Step 5:** `npm run build`. Expected: succeeds with no type errors. Commit `feat: dashboard scaffold, overview and jobs pages` and push.

### Task 10: Products, Drafts, Posts, Settings pages

**Files:** Create `frontend/src/pages/{Products,Drafts,Posts,Settings}.tsx`

- [ ] **Step 1: Products:** a table with image, title, price, rating, sales, commission %, score, and pin/exclude toggles. Filter by niche and search box.
- [ ] **Step 2: Drafts:** tabs for pending, approved, published, rejected and expired.
  - Each card shows a preview (rendered HTML from `/preview`), with the disclosure always visible, plus an editable text box.
  - **Approve** opens an optional datetime (default = next slot) and calls `approve`. **Reject** rejects.
- [ ] **Step 3: Posts:** a table with channel, published time (SP), product, sub-ID, link and attributed commission.
- [ ] **Step 4: Settings:**
  - A niches editor (name, keywords as comma-separated input, enabled).
  - A schedules editor with a cron input per job, showing the server's validation error.
  - A read-only connector status, with a banner **"Modo de teste: dados de exemplo / publicação desativada"** when on fixture or `publish_enabled=false`.
- [ ] **Step 5:** `npm run build` and `npm test -- --run`. Expected: both pass. Run `docker compose -f docker-compose.dev.yml up`, open `http://localhost:5173`, then click through:
  1. Run `ingest_offers`. Products appear.
  2. Run `build_drafts`. Drafts appear.
  3. Approve one, then run `publish_due` → a dry-run post shows in Posts.
- [ ] **Step 6:** Commit `feat: products, drafts, posts and settings pages` and push.

### Task 11: Packaging, SPA serving, CI workflow

**Files:** Create `Dockerfile`, `.dockerignore`, `docker-compose.yml`, `.github/workflows/deploy.yml`; modify `backend/app/main.py` (serve `frontend/dist`, with SPA fallback to `index.html` for non-`/api` paths); test `backend/tests/test_spa.py`

- [ ] **Step 1: Failing test** `test_spa_fallback`: with a temp dist dir containing `index.html`, `GET /drafts` returns it and `GET /api/nope` returns 404 JSON.
- [ ] **Step 2:** Implement. The dist path comes from a `STATIC_DIR` env var (default `../frontend/dist`). Run pytest. Expected: PASS.
- [ ] **Step 3: `Dockerfile`:**
  - Stage `web` (`node:24-slim`): `npm ci && npm run build`.
  - Stage `app` (`python:3.12-slim` + uv): `uv sync --frozen --no-dev`, copy backend and `web:/frontend/dist` → `/app/static`, `ENV STATIC_DIR=/app/static DATABASE_URL=sqlite:////data/hub.db TZ=America/Sao_Paulo`, `CMD uvicorn app.main:create_app --factory --host 0.0.0.0 --port 8000`.
  - `HEALTHCHECK` curls `/api/health`.
- [ ] **Step 4: `docker-compose.yml`:** service `affiliate_hub`, build `.`, `env_file: .env`, `ports: ["127.0.0.1:15177:8000"]`, volume `affiliate_hub_data:/data`, its own network, `restart: unless-stopped`. Model it on `C:\source\repos\my-bank\docker-compose.yml`.
- [ ] **Step 5:** Run `docker compose -p affiliate_hub up -d --build --wait`, then `curl http://127.0.0.1:15177/api/health`. Expected: `{"status":"ok","db":true,"scheduler":true}`. Opening `http://127.0.0.1:15177/` shows the dashboard. Then run `docker compose -p affiliate_hub down`.
- [ ] **Step 6: `deploy.yml`:** copy `my-bank`'s workflow (`workflow_dispatch`, `concurrency: deploy-production`, `environment: production`, Tailscale join with `hostname: affiliate-hub-deploy-${{ github.run_id }}`, SSH `deploy@100.64.0.1`). Prepend a `test` job (`ubuntu-24.04`):
  1. `astral-sh/setup-uv` → `cd backend && uv run pytest -q`
  2. `actions/setup-node` (24) → `cd frontend && npm ci && npm test -- --run && npm run build`

  The `deploy` job `needs: test`. Pin actions by commit SHA like my-bank.
- [ ] **Step 7:** Commit `feat: Docker packaging and manual deploy workflow` and push.

### Task 12: VPS setup and first deploy (droplets side)

Runs over Tailnet SSH, following `C:\source\repos\droplets\DROPLET_SETUP.md` ("Adding an external app" + "Deploys from GitHub Actions"). **Secrets never pass through chat.** Generate them on the host, or have the owner paste them into `.env` there.

- [ ] **Step 1: droplets repo:**
  - Add `ops/apps/affiliate_hub.env`:
    ```
    APP_NAME=affiliate_hub
    APP_SLUG=affiliate
    APP_REPO=git@github.com:thimastini/affiliate_hub.git
    APP_BRANCH=main
    APP_COMPOSE_FILE=docker-compose.yml
    APP_HEALTH_URL=http://127.0.0.1:15177/api/health
    ```
  - Add `control-center/sites/affiliate.caddy`, copying my-bank's Tailnet-only snippet with host `affiliate.fiders.com.br` → `127.0.0.1:15177`.
  - Add the app to the runbook's "What runs here" table and the loopback port list.
  - The Homepage card already exists (`0e6b5e4`).
  - Commit and push **only after asking the owner** (the droplets repo isn't covered by AGENTS.md).
- [ ] **Step 2: On the host:**
  1. Create the deploy key `~/.ssh/affiliate_hub_deploy_key`. The owner adds the public half as a read-only deploy key on `thimastini/affiliate_hub`.
  2. Clone to `/opt/apps/affiliate_hub` with `core.sshCommand`.
  3. Create `/opt/apps/affiliate_hub/.env` from `.env.example`, with `PUBLISH_ENABLED=false` and Shopee/Telegram values left empty for the owner to fill in.
  4. Run `git pull --ff-only` in `/opt/droplets`.
  5. `cd /opt/apps/affiliate_hub && docker compose -p affiliate_hub up -d --build --wait`
  6. `sh /opt/droplets/ops/docker-update.sh --init-app affiliate_hub /opt/apps/affiliate_hub`
  7. Redeploy Caddy and Homepage per the runbook.
- [ ] **Step 3: Verify.**
  - On the host, `curl -s http://127.0.0.1:15177/api/health` → ok.
  - From a Tailnet device, `https://affiliate.fiders.com.br` loads the dashboard.
  - The Homepage card shows container stats.
- [ ] **Step 4: CI secrets.** Create the GitHub `production` environment on `thimastini/affiliate_hub`, limited to `main`, with `TS_AUTHKEY`, `DEPLOY_SSH_KEY` and `DEPLOY_KNOWN_HOSTS`. A new deploy key pair gets its forced-command line appended to `/home/deploy/.ssh/authorized_keys`, set with `gh secret set ... --env production` piped from the host, never echoed. Run the Deploy workflow once. Expected: green.
- [ ] **Step 5:** Tell the owner what's left for them: fill in the Shopee App ID/Secret and the Telegram bot token/channel ID in `/opt/apps/affiliate_hub/.env`, then set `PUBLISH_ENABLED=true` when they're ready to go live.
