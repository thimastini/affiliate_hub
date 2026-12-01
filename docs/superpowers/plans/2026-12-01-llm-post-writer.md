# LLM Post Writer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Free OpenRouter models (with a paid fallback pool, then the template) write each draft's copy for four writing styles covering nine platforms, returned as validated JSON. Drafts get separate price and link fields, a free/paid regenerate button and per-platform copy buttons, and a banner shows whenever paid or template copy was used.

**Architecture:** A new `app/llm/` package holds the versioned brief and JSON schema (`brief.py`), validation (`validate.py`) and an OpenRouter client (`openrouter.py`). `services/copywriter.py` runs the pool chain and logs every attempt to `llm_calls`. `services/compose.py` turns a draft's JSON plus code-owned facts (price, link, disclosure) into each platform's final text. `build_drafts` gets a second pass, and the API and dashboard expose regenerate, overrides, pools and the alert.

**Tech Stack:** existing (FastAPI, SQLAlchemy/Alembic, httpx, pytest, React/TanStack Query/Tailwind) plus the OpenRouter Chat Completions API. No new dependencies.

**Spec:** `docs/superpowers/specs/2026-12-01-llm-post-writer-design.md` (approved)

## Global Constraints

- Repo rules: work on `main`, **commit and push after every task**, never commit secrets. Every command runs in Docker (`docker compose -f docker-compose.dev.yml run --rm --no-deps backend|frontend …`).
- **Disclosure** (replaces the long sentence everywhere, Telegram publishing included), from `compose.DISCLOSURES`:
  - every platform text's first line is `#publi | link de afiliado {Loja}` (Telegram/WhatsApp messages and Pinterest description included)
  - Instagram/Facebook/TikTok/Kwai/Shopee Video captions and Shorts description: the same first line
  - video on-screen text: a `#publi` line above the hook
  - `{Loja}` comes from the product's program: shopee/fixture → Shopee, mercado_livre → Mercado Livre, amazon → Amazon
  - the UI shows each platform's own label to switch on (Parceria paga, Divulgação de conteúdo, Inclui promoção paga)
  - validation rejects model output containing `#publi`
- **Price, link, coupons and percentages are never model-written.** Validation rejects model output containing `R$`, `%`, `http`, `www.`, `frete grátis`, `cupom`, or a banned phrase.
- JSON keys and limits, exactly:
  - `message.headline` ≤ 80, `message.hook` ≤ 220
  - `pinterest.title` ≤ 100, `pinterest.description` ≤ 450, `pinterest.hashtags` 3–8
  - `social.caption` ≤ 700, `social.hashtags` 3–10
  - `video.on_screen_hook` ≤ 60, `video.caption` ≤ 300, `video.shorts_title` ≤ 90, `video.hashtags` 3–8
- Pool chain: free (in order) → paid (in order, only if every free model failed, `paid_enabled`, and under `paid_daily_cap`, default 100) → template. Regenerate with an explicit pool uses **only** that pool, then the template.
- Every attempt is logged to `llm_calls` with pool `free | paid | template`.
- Banner: counts `llm_calls` with pool in (`paid`, `template`) and `created_at > Setting["llm_alert_ack_at"]`.
- Settings: `Setting["llm"] = {free: [ids], paid: [ids], paid_enabled: bool, paid_daily_cap: int}`. `OPENROUTER_API_KEY` comes from env. With no key → template, logged with `error="no api key"`.
- Draft overrides:
  - `price_override` must be > 0, and sets `price_set_at = now`
  - `link_override` must start with `https://`
  - neither override is touched by regenerate, and editing them never touches the copy
- The OpenRouter key stays on the VPS. The comparison runs there.

## Review Focus

1. **A model returns JSON wrapped in ```json fences, or with text before or after it.** Extract the first JSON object before failing; only then move on to the next model (test in Task 2).
2. **All free models return 429 during a `build_drafts` run of many drafts.** Each draft still gets copy (paid or template), the job never crashes, and the paid cap stops runaway spend (tests in Task 4).
3. **Model text containing `<`, `&` or `*`** must not break Telegram HTML or WhatsApp formatting (test in Task 3).
4. **`link_override` set on a draft:** Telegram publishes that exact link and doesn't call `make_link` (test in Task 5).
5. **A configured model id that no longer exists (404 from OpenRouter)** counts as a failure, the next model is tried, and the error is visible in recent calls (test in Task 2/4).

---

### Task 1: Real Shopee eval products + LLM core (brief, schema, validation, client)

**Files:**
- Create:
  - `backend/scripts/eval_products.json` (8 real products from shopee.com.br, collected in Chrome)
  - `backend/app/llm/{__init__,brief,validate,openrouter}.py`
  - `backend/tests/test_llm_core.py`

**Interfaces (produced):**
- `brief.PROMPT_VERSION: str` (e.g. `"v1"`), `brief.SCHEMA: dict` (JSON Schema for the 4 keys and limits above), `brief.Facts` dataclass `(title, price: Decimal, rating, sales, shop, niche, keywords: list[str])`, `brief.build_messages(facts: Facts, variant: str = PROMPT_VERSION) -> list[dict]`. Variants live in a dict so the comparison can run several.
- `validate.BANNED: tuple[str, ...]`, `validate.extract_json(text: str) -> dict` (raises `ValueError`), `validate.check(data: dict) -> list[str]` (an empty list means valid)
- `openrouter.LLMError(kind: str, message)` with kind in `rate_limit | http | timeout | invalid_json | not_found`
- `openrouter.LLMResult(data: dict, model: str, prompt_tokens: int, completion_tokens: int, cost: float, latency_ms: int)`
- `openrouter.OpenRouterClient(api_key: str, client: httpx.Client | None = None).complete(model: str, messages: list[dict], strict_schema: bool = True) -> LLMResult`: POST `https://openrouter.ai/api/v1/chat/completions`, timeout 45 s, `temperature 0.8`, `response_format` `json_schema` (strict) with `json_object` as the alternative, `usage: {include: true}`

- [ ] **Step 1:** Collect the products. Open shopee.com.br in Chrome and search the niche keywords (organizador cozinha, organizador gaveta, utensílios cozinha, plus 2 beauty and 1 pet product for spread). From each of 8 product pages record `{title, price, rating, sales, shop, niche, keywords}` into `eval_products.json`. Product facts only.
- [ ] **Step 2: Failing tests.**
  - `test_extract_json_handles_fences_and_prose`
  - `test_check_accepts_valid_sample` (a hand-written valid sample)
  - `test_check_rejects_price_percent_link_and_banned_phrase` (one case each)
  - `test_check_enforces_lengths_and_hashtag_counts`
  - `test_build_messages_includes_facts_and_never_asks_for_price` (the user message has the title, and the system prompt has the rule "nunca escreva preço")
  - `test_client_parses_success_with_usage_cost` (MockTransport)
  - `test_client_maps_429_404_timeout_and_bad_json_to_llmerror_kinds`
- [ ] **Step 3:** Run them. Expected: FAIL (modules missing).
- [ ] **Step 4:** Implement. Write the brief in pt-BR:
  - persona: "curadora de uma página de achadinhos para casa"
  - voice: "você", short sentences
  - style guidance per key, with 1 example each taken from the research (the Telegram ➡️/✅/🛒 rhythm, Pinterest benefit-first titles, Instagram question + CTA, video hook)
  - the hard rules and banned list
  - "responda só com JSON"
- [ ] **Step 5:** Run. Expected: PASS. Commit `feat: LLM brief, schema, validation and OpenRouter client` and push.

### Task 2: Model and prompt comparison (run on the VPS) → pool defaults

**Files:** Create `backend/scripts/eval_llm.py`, `docs/llm-model-comparison.md`; test `backend/tests/test_eval_script.py`

**Interfaces:**
- Consumes: Task 1.
- Produces:
  - `eval_llm.score(data: dict | None, error: str | None) -> dict` with `{valid, violations, chars}`
  - CLI `python -m scripts.eval_llm --models a,b --variants v1,v2 --out report.json` (reads `OPENROUTER_API_KEY` from env)
  - `DEFAULT_POOLS` constant in `app/llm/brief.py` holding the chosen `{free: [3 ids], paid: [3 ids]}`

- [ ] **Step 1: Failing test** `test_score_counts_violations` (a valid sample → valid with 0 violations; an output containing "R$" → 1 violation). Run it. Expected: FAIL. Implement `score`. Expected: PASS.
- [ ] **Step 2: Candidates.**
  - Free: every current `:free` model with JSON support (`google/gemma-4-31b-it:free`, `google/gemma-4-26b-a4b-it:free`, `nvidia/nemotron-3.5-super-vl:free`, `baidu/ernie-5.5-flash-preview:free`, `particle-ai/particle-1:free`, `recursive/flint-v1.0:free`)
  - Paid: `google/gemma-4-31b-it`, `qwen/qwen3.7-flash`, `deepseek/deepseek-v4.1-flash`, `google/gemma-4-26b-a4b-it`, `mistralai/mistral-small-24b-instruct-2501`
  - Re-list from `/api/v1/models` on the day of the run.
- [ ] **Step 3: Run on the VPS.**
  1. Copy the repo's `backend/` to `/tmp/ah-eval`.
  2. Run inside `ghcr.io/astral-sh/uv:python3.12-bookworm-slim` with `OPENROUTER_API_KEY` read from `/opt/droplets/control-center/.env` by the command itself, never echoed.
  3. Use 8 products × 2 prompt variants × each model.
  4. Copy the report back.
- [ ] **Step 4: Judge.** Rank by valid-JSON rate, then violations, then my naturalness read of 3 sampled outputs per model (pt-BR fluency, sounds like the researched posts, no AI tells), then latency (free) or cost (paid). Pick the top 3 per pool and the better prompt variant, and set `DEFAULT_POOLS` and `PROMPT_VERSION`.
- [ ] **Step 5:** Write `docs/llm-model-comparison.md` with frontmatter, the method, a results table and example outputs. Commit `feat: model comparison and default pools` and push.

### Task 3: Copywriter service, data model and composition

**Files:**
- Create:
  - `backend/app/services/copywriter.py`
  - `backend/app/services/compose.py`
  - Alembic revision
  - tests `test_copywriter.py`, `test_compose.py`
- Modify: `backend/app/models.py`, `backend/app/config.py` (`openrouter_api_key: str | None`)

**Interfaces:**
- Models:
  - `LlmCall(id, draft_id: int|None, model: str|None, pool: str, ok: bool, error: str|None, latency_ms: int|None, prompt_tokens, completion_tokens, cost: float|None, created_at)`
  - `Draft` gains `headline: str|None`, `content: JSON|None`, `price_override: Decimal|None`, `price_set_at: datetime|None`, `link_override: str|None`
- `copywriter.llm_config(session) -> dict` (defaults = `DEFAULT_POOLS`, `paid_enabled=True`, `paid_daily_cap=100`)
- `copywriter.write_copy(session, draft: Draft, client: OpenRouterClient | None, mode: Literal["auto","free","paid"] = "auto", now=None) -> str` returns the pool used. It sets `draft.content` (JSON plus a `meta` block `{model, pool, prompt_version, generated_at}`), `draft.headline` and `draft.text` (= hook), and logs one `LlmCall` per attempt.
- `copywriter.template_content(product) -> dict` (same schema, built from the title)
- `compose.price_and_date(draft, product, offer) -> tuple[Decimal, datetime]` (override wins)
- `compose.telegram_html(draft, product, offer, link: str) -> str`
- `compose.platform_texts(draft, product, offer) -> dict[str, str]` with keys `whatsapp, pinterest_title, pinterest_description, instagram, facebook, video_hook, video_caption, shorts_title`

- [ ] **Step 1: Failing tests** (fake client returning a scripted sequence of results or `LLMError`s):
  - `test_auto_uses_first_working_free_model`
  - `test_auto_falls_back_to_paid_only_after_all_free_fail`
  - `test_paid_disabled_or_cap_reached_goes_to_template`
  - `test_invalid_output_tries_next_model` (a validation failure counts as a failure)
  - `test_mode_free_never_uses_paid`
  - `test_no_api_key_logs_template_row`
  - `test_every_attempt_logged_with_pool`
  - `test_regenerate_keeps_price_and_link_overrides`
  - `test_telegram_html_escapes_model_text_and_uses_override_price_and_date`
  - `test_platform_texts_start_with_disclosure_and_whatsapp_has_link_placeholder`
  - `test_compose_falls_back_to_template_when_content_missing`
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement, plus the Alembic autogenerate revision and an upgrade check on a temp DB.
  - Telegram layout: `DISCLOSURE`, blank line, `➡️ <b>{headline}</b>`, `{hook}`, blank line, `✅ R$ x,xx (preço visto em dd/mm)`, `🛒 {link}`. All model text goes through `html.escape`.
  - WhatsApp: the same lines with `*headline*` and `🛒 [cole o link]`. Model `*` and `_` are stripped.
- [ ] **Step 4:** Replace `services/drafts.DISCLOSURE` usages with `compose.DISCLOSURES`. Update the existing disclosure tests to the new text, and add `test_each_platform_text_has_its_disclosure_prefix`.
- [ ] **Step 5:** Run the suite. Expected: PASS. Commit `feat: copywriter pool chain, draft copy fields and per-platform composition` and push.

### Task 4: Wire into jobs: build_drafts second pass and publishing with overrides

**Files:** Modify `backend/app/jobs/drafting.py`, `backend/app/jobs/publishing.py`, `backend/app/scheduler.py` (`JobContext.llm: OpenRouterClient | None`); test `test_llm_jobs.py`

- [ ] **Step 1: Failing tests:**
  - `test_build_drafts_writes_copy_for_new_drafts_only`
  - `test_build_drafts_survives_all_models_failing` (every draft ends with template content, and the job returns its count)
  - `test_publish_uses_link_override_without_make_link`
  - `test_publish_uses_compose_and_override_price`
  - `test_publish_without_content_uses_template_copy`
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement.
  - `build_drafts(session, per_niche, program, llm=None)` commits the drafts, then calls `write_copy(..., mode="auto")` per new draft, committing each time.
  - `publish_due`:
    - if `link_override` is set, `link = link_override` and `make_link` isn't called; otherwise the current behaviour
    - the text comes from `compose.telegram_html`
  - `make_context` builds the client when `settings.openrouter_api_key` is set.
- [ ] **Step 4:** Run the suite. Expected: PASS. Commit `feat: generate copy in build_drafts; publish with overrides` and push.

### Task 5: API

**Files:** Modify `backend/app/api/drafts.py`, `backend/app/api/settings.py`; create `backend/app/api/llm.py`; test `test_llm_api.py`

**Interfaces (JSON):**

| Method + path | Behaviour |
|---|---|
| `PATCH /api/drafts/{id}` | Adds `headline`, `price_override` (number or null), `link_override` (string or null). Validation as in Global Constraints (422). Setting a price sets `price_set_at`. |
| `POST /api/drafts/{id}/regenerate` | Body `{pool: "free" \| "paid"}`. Allowed on pending/approved/failed (409 otherwise). Returns the draft. |
| `GET /api/drafts/{id}/texts` | `{telegram_html, ...platform_texts}` |
| `GET /api/settings/llm` | The pools config + `{api_key: "configured" \| "missing"}`. The key value is never returned. |
| `PUT /api/settings/llm` | Ids must be non-empty strings, `paid_daily_cap` must be ≥ 0. |
| `GET /api/llm/status` | `{alert: {count, paid, template, last_error, since}, recent: [20 calls]}` |
| `POST /api/llm/ack` | Sets `llm_alert_ack_at = now`. |

`draft_dict` adds `headline`, `has_content`, `meta` (model/pool), `price_override`, `link_override` and `effective_price`.

- [ ] **Step 1: Failing tests:**
  - `test_patch_price_and_link_validation`
  - `test_price_override_sets_price_set_at`
  - `test_regenerate_free_and_paid` (fake client injected through a dependency)
  - `test_regenerate_rejected_on_published`
  - `test_llm_settings_roundtrip_and_no_key_leak`
  - `test_status_counts_since_ack`
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement. Add a `get_llm_client` dependency that tests override.
- [ ] **Step 4:** Run the suite. Expected: PASS. Commit `feat: API for regenerate, overrides, LLM pools and alert` and push.

### Task 6: Dashboard

**Files:**
- Modify: `frontend/src/api/{client,hooks}.ts`, `frontend/src/pages/{Drafts,Settings}.tsx`, `frontend/src/App.tsx`
- Create: `frontend/src/lib/copy.ts` + `copy.test.ts`
- Design: the existing system (price-tag yellow, ink navy, Bricolage/Figtree), following the frontend-design skill.

- [ ] **Step 1: Failing test** `copy.test.ts`: `parsePrice("29,90") === 29.9`, `parsePrice("1.234,50") === 1234.5`, `parsePrice("abc") === null`, `isHttpsUrl`. Implement. Run `npm test -- --run`. Expected: PASS.
- [ ] **Step 2: Rascunhos.** Each draft gets:
  - inputs for **Título** (headline), **Texto** (hook), **Preço** (BRL, placeholder = product price) and **Link** (placeholder "link rastreado automático", with a note that a custom link isn't tracked), each saved independently
  - a `[Grátis | Pago]` segmented toggle plus **Gerar de novo** (**Gerar texto** when `has_content` is false), with a spinner and a note "substitui título e texto"
  - a "Gerado por {model} ({pool})" line
  - an "Outras plataformas" disclosure list: WhatsApp, Pinterest title and description, Instagram, Facebook, Vídeo hook and caption, Shorts title, each with **Copiar** (`navigator.clipboard`) and "Copiado" feedback
- [ ] **Step 3: Ajustes.** A "Modelos de IA" section:
  - two ordered lists (Grátis, Pagos) with add input, remove and up/down
  - a paid-enabled switch and a daily cap input
  - key status
  - recent calls table: time, model, pool, ok or error, latency, cost
- [ ] **Step 3b:** Under each platform's copy block, add a one-line reminder of that platform's own disclosure tool (Instagram/Facebook: ative "Parceria paga"; TikTok: ative "Divulgação de conteúdo"; YouTube: marque "Inclui promoção paga").
- [ ] **Step 4: Global banner** in `App.tsx`, shown when `status.alert.count > 0`. Text: "A IA usou modelos pagos {n}× / texto padrão {m}× desde {data}. Último erro: …", with buttons **Ver em Ajustes** and **Entendi** (ack).
- [ ] **Step 5:** `npm run build` and `npm test -- --run`. Expected: both pass. Browser check against the dev stack with a fake key (expect template fallback and a visible banner), screenshots on desktop and mobile. Commit `feat: dashboard for AI copy, overrides, model pools and alert` and push.

### Task 7: Deploy and live check

- [ ] **Step 1:** On the VPS, copy `OPENROUTER_API_KEY` server-side from `/opt/droplets/control-center/.env` into `/opt/apps/affiliate_hub/.env`, never printed, with a backup of the file.
- [ ] **Step 2:** Run the updater (`systemctl start docker-update.service`). Expected: `deployed app affiliate_hub at <head>`, healthy.
- [ ] **Step 3:** In the live dashboard, run **Criar rascunhos**. Expected: new drafts show "Gerado por <free model> (free)" and all platform texts start with the disclosure.
- [ ] **Step 4:** Regenerate one draft with **Pago**. Expected: a paid model is used, and the banner appears and clears after **Entendi**.
- [ ] **Step 5:** Approve one draft with a price override, and publish it to the test chat through **Publicar aprovados**. Expected: the Telegram message shows the AI headline and hook, the overridden price with today's date, and the disclosure.
