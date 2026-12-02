# Phase 1: Firestore and Firebase login, implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Move the hub from SQLite to Firestore with every record owned by a person, put the hub behind Firebase Google sign-in, and keep it inside the free tier. Thiago becomes the first user.

**Architecture:**
- A new `app/store/` package wraps the Firestore client for one person (`Db(client, uid)`). It returns plain dataclass records whose attribute names match today's ORM models, so compose, publishers and render code barely change; only queries and saves change.
- FastAPI gets the person from a Firebase session cookie.
- The scheduler runs one job per person per task, keeps job status in memory, and writes history only for runs that did something.
- Local runs and tests use the Firebase emulators (project `demo-fid-affiliate-hub`).

**Tech Stack:** FastAPI, firebase-admin (Auth, Firestore), APScheduler 3, React 19 + Vite + TanStack Query, Firebase JS SDK (auth only in this phase), Firebase CLI emulators (Java 21).

**Spec:** `docs/superpowers/specs/2026-12-02-multi-user-firebase-design.md`. Phases 2–5 get their own plans.

## Global Constraints

- **Free tier:** Firestore Spark limits are 50,000 reads, 20,000 writes and 20,000 deletes a day, and 1 GiB stored. No code path may read a whole collection on a timer.
- **Location and projects:**
  - Firestore location: `southamerica-east1`, `(default)` database only.
  - Real project `fid-affiliate-hub`.
  - Emulator project `demo-fid-affiliate-hub`.
- **Firestore access:**
  - Firestore is accessed only by the server (Admin SDK).
  - `firestore.rules` denies all client access.
  - Every composite query has an entry in `firestore.indexes.json`.
- **Data types:**
  - Money and rates are stored as strings and read back as `Decimal`.
  - Datetimes are stored as UTC timestamps and read back tz-aware (`UTC`).
- **Session cookie:**
  - Name `__session`; HttpOnly, Secure (except under the emulator), SameSite=Lax, 14 days.
  - Allow-list from `ALLOWED_EMAILS` (comma-separated, case-insensitive).
- **Requests that change data:** they need a same-origin `Origin` header, or none (same-origin fetches from older browsers).
- **Drafts per day:** a total across niches, default 5, range 1–30. The search saves about 2 × drafts per day. Niches take turns.
- **Retention:**
  - Rejected and expired drafts, with their posts, LLM calls and media files, after 90 days.
  - `jobRuns` and `llmCalls` after 30 days.
- **Link page (phase 1):**
  - Keeps today's single-person layout at `/` and `/video/`. It's written for the first email in `ALLOWED_EMAILS`.
  - Ruling: handles don't exist until phase 3, so `BIO_DEFAULT_HANDLE` replaces this then.
  - Its item lists are kept in `<data_dir>/bio/<uid>.json`, outside the public folder.
- **Shared keys for now:** in phase 1, Shopee keys, the Telegram channel and the Pinterest token still come from the settings file and apply to every user. Only Thiago's email may be in `ALLOWED_EMAILS` until phase 2 ships.
- **Dependencies:** add only `firebase-admin` (backend) and `firebase` (frontend). Remove `sqlalchemy` and `alembic`.
- **Git:** commit and push to `main` after each task (AGENTS.md). No secrets in git: the service-account JSON lives only on the server.
- **Tests:** run under the emulators.
  - Locally, from the repo root: `firebase emulators:exec --only auth,firestore --project demo-fid-affiliate-hub "cd backend && .venv/Scripts/python.exe -m pytest -q -p no:cacheprovider"`.
  - Below this is called **TEST**.
  - Frontend: `docker compose -f docker-compose.dev.yml run --rm --no-deps frontend sh -c "npx tsc -b && npx vitest run"` (**FTEST**).

## Review Focus

1. **A missing composite index in production.** The emulator doesn't enforce indexes, so the first real query returns 500. Task 2 adds a test that every query the store declares has a matching entry in `firestore.indexes.json`.
2. **Two runs of the same job for the same person at once.** "Run now" plus the scheduled tick could publish a draft twice. Task 9 tests that the second run is skipped.
3. **Money and time round-trips.** A price read back as float, or a naive datetime, would show wrong prices or schedule at the wrong hour. Task 2 tests that `Decimal("29.90")` and an aware datetime survive a save/load.
4. **The session cookie missing on the way back from Google, Meta or TikTok.** The connect flow then fails. Task 10 tests that the callback route accepts the cookie on a plain GET with no Origin. Task 14 checks it live.
5. **Quota creep from reads in a loop.** Task 14 checks the Firestore usage page 24 hours after go-live. Over 60% of the free reads means stop and tune before phase 2.

---

### Task 1: Firebase tooling, emulators and test harness

**Files:**
- Create: `firebase.json`, `.firebaserc`, `firestore.rules`, `firestore.indexes.json` (empty `{"indexes": [], "fieldOverrides": []}` for now)
- Modify: `backend/pyproject.toml` (add `firebase-admin`; keep sqlalchemy/alembic until Task 13), `backend/uv.lock`
- Modify: `backend/tests/conftest.py` (add `fs`, `db` fixtures; the SQLite fixtures stay until Task 13)
- Modify: `docker-compose.dev.yml` (an `emulators` service: `node:24` + `openjdk-21-jre-headless` + `firebase-tools`, running `firebase emulators:start --only auth,firestore --project demo-fid-affiliate-hub`, ports 9099/8080; the backend service gets `FIRESTORE_EMULATOR_HOST=emulators:8080`, `FIREBASE_AUTH_EMULATOR_HOST=emulators:9099`, `GOOGLE_CLOUD_PROJECT=demo-fid-affiliate-hub`)
- Modify: `.github/workflows/deploy.yml` (in the backend test step: `actions/setup-java` with temurin 21, `npm i -g firebase-tools`, run the tests under `firebase emulators:exec`)
- Test: `backend/tests/test_store_emulator.py`

**Interfaces:**
- Produces:
  - fixture `fs` (a `google.cloud.firestore.Client` against the emulator; the emulator is wiped before each test);
  - fixture `db` (`Db(fs, "u1")`, added in Task 2).
  - `firebase.json` emulators: auth 9099, firestore 8080, ui disabled, `singleProjectMode: true`. `firestore.rules` path, `firestore.indexes.json` path, location `southamerica-east1`.

- [ ] **Step 1: Write the failing test** `test_emulator_round_trip(fs)`: write `{"a": 1}` to `t/x` and read it back equal. Plus `test_each_test_starts_empty(fs)`: `list(fs.collection("t").stream()) == []`.
- [ ] **Step 2:** Run TEST. Expected: FAIL, fixture `fs` not found.
- [ ] **Step 3: Implement the fixture.**
  - The `fs` fixture: if `FIRESTORE_EMULATOR_HOST` is unset, `pytest.exit("run tests under the Firebase emulators: see docs/superpowers/plans/2026-12-02-phase1-firestore-login.md")`.
  - It builds `firestore.Client(project="demo-fid-affiliate-hub")`.
  - Before each test it sends `DELETE http://$FIRESTORE_EMULATOR_HOST/emulator/v1/projects/demo-fid-affiliate-hub/databases/(default)/documents` with httpx.
  - `firestore.rules`: `rules_version='2'; service cloud.firestore { match /databases/{db}/documents { match /{doc=**} { allow read, write: if false; } } }`.
- [ ] **Step 4:** Run TEST. Expected: the 2 new tests pass and all 290 existing (SQLite) tests still pass.
- [ ] **Step 5:** Commit `chore: Firebase emulators, rules and Firestore test fixture` and push.

### Task 2: Store core (Db, records, conversions, index registry)

**Files:**
- Create: `backend/app/store/__init__.py` (exports `Db`), `backend/app/store/base.py`, `backend/app/store/records.py`
- Test: `backend/tests/test_store_core.py`

**Interfaces:**
- Produces:
  - `class Db: client: firestore.Client; uid: str`, with:
    - `user_ref() -> DocumentReference` (`users/{uid}`);
    - `col(name) -> CollectionReference` (`users/{uid}/{name}`);
    - `next_post_number() -> int` (a transaction on `users/{uid}.post_seq`, starting at 1).
  - `encode(value) / decode(value)`: `Decimal` ↔ `str` (tagged as `{"$dec": "29.90"}`), datetime → aware UTC, recursive over dicts and lists.
  - `records.py`: dataclasses with the same field names as today's models (minus integer IDs and `program_id`):
    - `Niche(id: str, name, keywords, enabled)`;
    - `Product(id: str, program: str, external_id, title, url, image_url, price: Decimal|None, rating, sales, shop_name, niche_id: str|None, pinned, excluded, score, commission_rate: Decimal, extra_commission_rate: Decimal, seen_at, updated_at)`;
    - `Draft(id: str, product_id: str, ...all current fields..., media: list[dict])`;
    - `Post(number: int, draft_id: str, channel, external_post_id, sub_id, link, published_at, title, price: Decimal|None, image_url, niche: str, headline)`;
    - `Conversion(id: str, program, external_order_id, sub_id, order_value, commission, status, ordered_at, channel, niche, product_title)`;
    - `JobRun(id: str, job_name, started_at, finished_at, status, message)`;
    - `LlmCall(id: str, draft_id: str|None, model, pool, ok, error, latency_ms, prompt_tokens, completion_tokens, cost, created_at)`.
  - `load(cls, snapshot) -> record` and `dump(record) -> dict` (dataclass fields through encode/decode; `id` comes from the doc ID).
  - `INDEXES: list[tuple[str, tuple[tuple[str, str], ...]]]`: the registry each store module appends its composite queries to, as `(collection, ((field, "ASCENDING"|"DESCENDING"), ...))`.

- [ ] **Step 1: Write the failing tests.**
  - `test_money_and_time_survive_a_round_trip(db)`: dump/save/load a Product with `price=Decimal("29.90")`, `seen_at=datetime(2026,12,1,15,tzinfo=UTC)`. Assert `loaded.price == Decimal("29.90")` and `isinstance(loaded.price, Decimal)`, and that `loaded.seen_at == ...` and `.tzinfo` is not None.
  - `test_post_numbers_count_up_per_person(fs)`: `Db(fs,"a").next_post_number()` returns 1 then 2; `Db(fs,"b").next_post_number() == 1`.
  - `test_every_declared_query_has_an_index()`: import all store modules; for each `INDEXES` entry, there is a matching index in `firestore.indexes.json` (collectionGroup, fields and order).
- [ ] **Step 2:** Run TEST. Expected: FAIL, `app.store` not found.
- [ ] **Step 3:** Implement `base.py` and `records.py` as above.
- [ ] **Step 4:** Run TEST. Expected: PASS (the index test passes with an empty registry).
- [ ] **Step 5:** Commit `feat(store): Firestore Db per person, records and type round-trips` and push.

### Task 3: Users, settings and secrets

**Files:**
- Create: `backend/app/store/users.py`
- Modify:
  - `backend/app/services/integrations.py`, `tiktok.py`, `instagram.py`, `youtube.py`;
  - `copywriter.py` (`llm_config`), `drafts.py` (`posting_window`), `bio.py` (`config`);
  - `backend/app/scheduler.py` (`saved_schedules`).
- Test: `backend/tests/test_store_users.py`. Port the settings parts of `test_integrations.py`, `test_tiktok.py`, `test_instagram.py`, `test_youtube.py` and `test_config.py` to `db`.

**Interfaces:**
- Produces, in `store/users.py`:
  - `ensure_user(client, uid, email, name) -> None`: creates `users/{uid}` with defaults on first sign-in, including `drafts_per_day: 5`.
  - `get_setting(db, key, default=None) -> dict`
  - `put_setting(db, key, value: dict | None) -> None`: settings live as map fields on the user doc under `settings.<key>`.
  - `get_secret(db, name) -> dict` and `put_secret(db, name, value: dict | None) -> None`: `users/{uid}/private/{name}`.
  - `all_uids(client) -> list[str]`.
  - `put_oauth_state(client, state, uid, provider) -> None`
  - `take_oauth_state(client, state, provider) -> str | None`: returns the uid. It's deleted on read and is None after 15 minutes.
- In the services, every `session: Session` parameter becomes `db: Db`. The `_get`/`_put` helpers in tiktok/instagram/youtube are replaced by `get_secret`/`put_secret`, and OAuth state moves to `put_oauth_state`/`take_oauth_state`. Callbacks then also require `take_oauth_state(...) == db.uid` (wired in Task 10).

- [ ] **Step 1: Write the failing tests.**
  - `test_settings_are_per_person(fs)`: put `llm` for `a`, and `b` reads the default.
  - `test_secrets_live_in_private_docs(db)`: `put_secret(db,"tiktok_tokens",{...})`. The user doc has no `access_token` anywhere, and `get_secret` returns it.
  - `test_oauth_state_is_single_use_and_expires(fs, monkeypatch)`: a second take returns None. Patch `time.time` +16 minutes and get None.
- [ ] **Step 2:** Run the new and ported tests. Expected: FAIL.
- [ ] **Step 3:** Implement `users.py` and port the listed services.
- [ ] **Step 4:** Run TEST. Expected: the new tests and the ported settings tests pass.
- [ ] **Step 5:** Commit `feat(store): per-person settings, secrets and OAuth states` and push.

### Task 4: Niches and products, quality-first search

**Files:**
- Create: `backend/app/store/catalog.py`
- Modify:
  - `backend/app/jobs/ingest.py`;
  - `backend/app/api/products.py` and `backend/app/api/settings.py` (niches);
  - `backend/app/services/scoring.py` (unchanged function, new caller).
- Test: port `test_ingest.py`, `test_scoring.py`, `test_fixture_connector.py`, and the product/niche parts of `test_api.py`. Add tests to `test_ingest.py`.

**Interfaces:**
- Produces, in `store/catalog.py`:
  - `niches(db, enabled_only=False) -> list[Niche]` and `save_niches(db, niches: list[Niche]) -> None`
  - `get_products(db, ids: list[str]) -> dict[str, Product]`: one `get_all`.
  - `save_product(db, p: Product) -> None`
  - `list_products(db, niche_id: str|None, page_size=50, after: str|None) -> list[Product]`: ordered by score desc. Index `("products", (("niche_id","ASCENDING"),("score","DESCENDING")))`.
  - `best_unposted(db, niche_id, exclude_ids: set[str], limit) -> list[Product]`
  - `product_id(program, external_id) -> str`: returns `f"{program}_{external_id}"`.
- Changes:
  - `ingest_offers(db, connector, max_pages=3) -> int`: fetch every keyword's pages, dedupe by external ID, and score in memory with `scoring.score`. Read the top 30 with `get_products`, drop `excluded`, keep pinned. Save the top `2 * drafts_per_day`; the return value is the number saved.
  - `latest_offer` is removed: the commission fields live on `Product`. `compose.price_and_date` and `_price_line` take the product's fields; give them an `offer=None` shim only if a caller still needs it, otherwise remove the parameter.

- [ ] **Step 1: Write the failing tests.**
  - `test_search_keeps_only_twice_drafts_per_day(db)`: a fixture connector returns 40 offers, `drafts_per_day=5`, so 10 products are saved, and they're the 10 highest scores.
  - `test_excluded_products_are_not_saved_again(db)`
  - `test_pinned_products_are_refreshed_even_if_not_top(db)`
  - `test_search_reads_at_most_thirty_product_docs(db, monkeypatch)`: count calls through a wrapped `get_products`; one call with ≤30 IDs.
- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3:** Implement `catalog.py`, the new ingest, and the products/niches APIs on `db`.
- [ ] **Step 4:** Run TEST. Expected: the new and ported tests pass. Add the index entries to `firestore.indexes.json` so the index test passes.
- [ ] **Step 5:** Commit `feat: quality-first product search on Firestore` and push.

### Task 5: Drafts, drafts per day, AI call logs

**Files:**
- Create: `backend/app/store/drafts.py`
- Modify:
  - `backend/app/jobs/drafting.py`;
  - `backend/app/services/drafts.py` (approve, next free slot, expire);
  - `backend/app/services/copywriter.py` (LlmCall logging);
  - `backend/app/api/drafts.py`, `backend/app/api/llm.py`.
- Test: port `test_drafts.py`, `test_content_edits.py`, `test_copywriter.py`, `test_llm_*.py`, `test_free_toggle.py`, `test_rate_limits.py`, `test_review_fixes.py`, `test_minor_fixes.py`, and the draft parts of `test_api.py`.

**Interfaces:**
- Produces, in `store/drafts.py`:
  - `get(db, draft_id) -> Draft | None` and `save(db, d: Draft) -> Draft`: assigns the ID on create.
  - `list_by_status(db, status, page_size=50, after=None) -> list[Draft]`: index `("drafts", (("status","ASCENDING"),("created_at","DESCENDING")))`.
  - `counts(db) -> dict[str,int]`: one `count()` aggregation per status.
  - `due(db, now) -> list[Draft]`: `status=="approved"`, `scheduled_for <= now`; index `("drafts", (("status","ASCENDING"),("scheduled_for","ASCENDING")))`.
  - `recent_product_ids(db, since) -> set[str]`: drafts with `created_at >= since`, status in pending/approved/published; index `("drafts", (("status","ASCENDING"),("created_at","ASCENDING")))`.
  - `log_llm_call(db, call: LlmCall) -> None` and `llm_calls(db, since, limit) -> list[LlmCall]`
- Changes:
  - `build_drafts(db, program, llm=None) -> int`: takes `drafts_per_day` from the user doc, minus drafts already created today (São Paulo date). Niches take turns, each putting forward its best unposted product, then its second best. A niche whose next candidate has `score < 0.3` passes its turn. (Ruling: the 0.3 cut-off stands for "no weak products"; it's tunable later.)
  - The API's draft IDs become strings. Routes keep their paths, with `{draft_id}: str`.

- [ ] **Step 1: Write the failing tests.**
  - `test_drafts_per_day_is_a_total_shared_in_turns(db)`: 3 niches with 4 strong products each, `drafts_per_day=5`, so the niche counts are `[2,2,1]` in niche order.
  - `test_a_niche_without_good_products_passes_its_turn(db)`: one niche only weak (score 0.1), so all 5 come from the others.
  - `test_the_daily_total_counts_drafts_already_made_today(db)`: run twice in one day, and the second run creates 0.
  - `test_drafts_per_day_is_capped_between_1_and_30(client)`: PUT 0 → 422, PUT 31 → 422, PUT 30 → 200.
- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3:** Implement the store, drafting and services; port the APIs. Add `PUT /api/settings/drafts-per-day {"value": int}` to `api/settings.py`, and include `drafts_per_day` in `GET /api/settings`.
- [ ] **Step 4:** Run TEST. Expected: PASS, with index entries added.
- [ ] **Step 5:** Commit `feat: drafts per day shared across niches, drafts on Firestore` and push.

### Task 6: Media on disk, per person

**Files:**
- Modify: `backend/app/services/media.py`, `backend/app/api/media.py`
- Test: port `test_media.py`

**Interfaces:**
- Produces:
  - `media_root(uid) -> Path` (`MEDIA_DIR/<uid>`)
  - `path_of(uid, stored_name) -> Path`, where `stored_name = "<draft_id>/<hex>.<ext>"`. It rejects `..`, absolute paths and other users' paths.
  - `publishable(db, draft) -> list[tuple[str, Path, str]]`: reads `draft.media`, with no extra query.
  - Upload, reorder and delete edit `draft.media` and save the draft.
  - `GET /api/media/{draft_id}/{file}` serves `media_root(db.uid)/draft_id/file` with no Firestore read. Path checks as today; 404 if missing.

- [ ] **Step 1: Write the failing tests.**
  - `test_one_person_cannot_load_anothers_media(fs, tmp_path)`: file under `a`, request as `b`, get 404.
  - `test_serving_media_reads_no_documents(client, monkeypatch)`: wrap `fs.document`/`collection` reads and assert zero calls during GET.
- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3:** Implement as above. Frontend media URLs change in Task 11.
- [ ] **Step 4:** Run TEST. Expected: PASS.
- [ ] **Step 5:** Commit `feat: media files stored per person, served without lookups` and push.

### Task 7: Posts, publishing, links, commissions, earnings

**Files:**
- Create: `backend/app/store/posts.py`
- Modify:
  - `backend/app/jobs/publishing.py`, `backend/app/jobs/conversions.py`;
  - `backend/app/services/links.py`, `backend/app/services/earnings.py`;
  - `backend/app/api/posts.py`, `backend/app/api/overview.py`, and `copy_link` in `api/drafts.py`.
- Test: port `test_publishing.py`, `test_links.py`, `test_pinterest.py`, the publisher parts of `test_instagram.py`, `test_tiktok.py` and `test_youtube.py`, and the earnings/overview parts of `test_api.py`.

**Interfaces:**
- Produces, in `store/posts.py`:
  - `create(db, post: Post) -> Post`: the number comes from `db.next_post_number()`; doc ID `str(number)`.
  - `update(db, post) -> None` and `delete(db, number) -> None`
  - `for_draft(db, draft_id, channel) -> list[Post]`: index `("posts", (("draft_id","ASCENDING"),("channel","ASCENDING")))`.
  - `recent(db, channels: list[str], limit) -> list[Post]`: index `("posts", (("channel","ASCENDING"),("published_at","DESCENDING")))`.
  - `by_sub_ids(db, sub_ids: list[str]) -> dict[str, Post]`: `in` queries of 30.
  - `save_conversion(db, c: Conversion) -> bool`: doc ID `f"{order}_{sub_id or 'none'}"`; True if new.
  - `conversions_between(db, start, end) -> list[Conversion]`
- Changes:
  - When publishing creates a post, it copies the product title, price, image, niche name and draft headline onto the post.
  - Conversions copy channel, niche and title from the post matched by `sub_id`.
  - `earnings(db, start, end, include_fixture=False)` totals in Python over `conversions_between`, with the same output shape as today.
  - `publish_due(db, connector, publishers, now) -> int`: same rules as today. It returns how many posts went out, so the caller knows whether to rebuild the link page.

- [ ] **Step 1: Write the failing tests.**
  - `test_posts_carry_what_the_link_page_needs(db)`: after `publish_due`, the post has title, price (Decimal), image, niche and headline.
  - `test_earnings_group_by_channel_without_reading_posts(db, monkeypatch)`: a spy on `store.posts` shows no calls during `earnings`.
  - `test_post_numbers_and_sub_ids_match(db)`: `sub_id == f"{code}-{number}"`.
- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run TEST. Expected: PASS, with index entries added.
- [ ] **Step 5:** Commit `feat: posts and commissions on Firestore, with link-page fields copied` and push.

### Task 8: Link page from an item list on disk

**Files:**
- Modify: `backend/app/services/bio.py`, `backend/app/api/bio.py`, `backend/app/config.py` (`data_dir: str = "./data"`)
- Test: port `test_bio.py`

**Interfaces:**
- Produces:
  - `items_path(uid) -> Path` (`<data_dir>/bio/<uid>.json`)
  - `add_post(db, post: Post) -> None`: appends to the person's list and keeps the newest 100 per page channel group, as in `PAGE_CHANNELS`.
  - `refresh_prices(db, products: dict[str, Product]) -> None`
  - `refresh(db) -> dict | None`: renders from the JSON. If the file is missing, it rebuilds once from `store.posts.recent(...)`.
  - `page_owner(client) -> str | None`: the uid of the first email in `ALLOWED_EMAILS`. Only that uid's refresh writes the public `/` and `/video/` pages; refresh for anyone else is a no-op in phase 1.
- Triggers: `publish_due > 0`, `copy_link`, `PUT /api/bio`, and the daily search (prices). The every-5-minutes rebuild from commit b651cf0 is removed.
- Unchanged: dry-run exclusion, dedupe per draft, MAX_AGE (90 days), and HTML escaping.

- [ ] **Step 1: Write the failing tests.**
  - `test_rebuilding_the_page_reads_no_documents(db, tmp_path, monkeypatch)`: with the item file present, a spy on Firestore reads counts 0 during `refresh`.
  - `test_a_missing_item_file_is_rebuilt_once_from_posts(db, tmp_path)`
  - `test_item_list_lives_outside_the_public_folder(db, tmp_path)`: the JSON path is not under `bio_dir`.
  - `test_publishing_nothing_does_not_rewrite_the_page(...)`: the page's mtime is unchanged after a `publish_due` that returns 0.
  - `test_only_the_page_owner_writes_the_public_page(fs, tmp_path)`
- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run TEST. Expected: PASS.
- [ ] **Step 5:** Commit `feat: link page rebuilt from an on-disk item list, only after changes` and push.

### Task 9: Scheduler per person, job status in memory

**Files:**
- Create: `backend/app/store/jobs.py`
- Modify: `backend/app/scheduler.py`, `backend/app/api/jobs.py`, `backend/app/main.py` (lifespan)
- Test: port `test_scheduler.py` and the jobs parts of `test_api.py`

**Interfaces:**
- Produces:
  - `store/jobs.py`:
    - `record_status(db, name, run: JobRun) -> None` (`users/{uid}/jobs/{name}`)
    - `add_history(db, run) -> None`
    - `history(db, name, limit) -> list[JobRun]`: index `("jobRuns", (("job_name","ASCENDING"),("started_at","DESCENDING")))`.
  - `scheduler.py`:
    - `STATUS: dict[tuple[str,str], JobRun]`, an in-memory map of (uid, job) to the last run, loaded at startup from `users/*/jobs/*` (one read per job per person).
    - `run_job(name, client, uid, settings) -> JobRun`: the lock is per (uid, name), and a second concurrent run is recorded as skipped. It always updates `STATUS` and `record_status`. It writes history only if the run failed or its message reports a non-zero count.
    - `build_scheduler(client, settings)` adds `f"{name}:{uid}"` for every uid in `all_uids`, using that person's saved schedules.
    - `sync_user_jobs(scheduler, client, uid, settings)` is called on first sign-in and after `PUT /api/settings/schedules`.
    - `missed_jobs(db, now)` and `mark_interrupted_runs(client)` behave as today, per person.
  - `GET /api/jobs` reads `STATUS` only.
  - `make_context(settings, db) -> JobContext` keeps its signature, with `db` in place of `session`. It reads the user doc and secrets once.
- The publishing job calls `bio.refresh(db)` only when `publish_due` returned more than 0.

- [ ] **Step 1: Write the failing tests.**
  - `test_listing_jobs_reads_no_documents(client, monkeypatch)`: a spy counts 0 Firestore reads.
  - `test_runs_that_did_nothing_leave_no_history(db)`: a `publish_due` returning 0 adds no `jobRuns` doc but updates `jobs/publish_due`.
  - `test_failed_runs_are_kept(db)`
  - `test_same_job_for_the_same_person_never_runs_twice_at_once(fs)`: hold the lock and call again; status is `skipped`.
  - `test_each_person_gets_their_own_jobs(fs)`: two users, so the scheduler has `publish_due:a` and `publish_due:b`.
- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run TEST. Expected: PASS.
- [ ] **Step 5:** Commit `feat: per-person scheduler with in-memory job status` and push.

### Task 10: Sign-in, sessions and per-request person

**Files:**
- Create: `backend/app/auth.py`, `backend/app/api/session.py`
- Modify:
  - `backend/app/config.py` (`allowed_emails: str = ""`, `firebase_project: str = "fid-affiliate-hub"`, `session_days: int = 14`);
  - `backend/app/main.py` (initialize the Firebase app once; include the session router; every router except health and session depends on `current_db`);
  - every `api/*.py`: `session: Session = Depends(get_session)` becomes `db: Db = Depends(current_db)`.
- Test: `backend/tests/test_auth.py`. `conftest.client` overrides `current_db` to `Db(fs, "u1")` after `ensure_user`.

**Interfaces:**
- Produces:
  - `auth.current_db(request) -> Db`:
    - reads the `__session` cookie and runs `auth.verify_session_cookie(cookie, check_revoked=True)`, cached for 5 minutes by cookie hash;
    - checks `email` against the allow-list, with 401 if missing or invalid and 403 if not allowed;
    - for POST, PUT, PATCH and DELETE, requires `Origin` to be absent or equal to `settings.hub_url`, else 403.
  - `POST /api/session {"id_token": str}`: verifies the token, checks the allow-list, then `ensure_user`, `sync_user_jobs`, `create_session_cookie(expires_in=14 days)`, and sets the cookie. It returns `{"email","name"}`.
  - `GET /api/session` returns the same, or 401.
  - `DELETE /api/session` runs `revoke_refresh_tokens(uid)` and clears the cookie.
  - The OAuth `callback` routes need `take_oauth_state(state, provider) == db.uid`, else redirect `?x=failed`.

- [ ] **Step 1: Write the failing tests.** They use the Auth emulator: create a user with `firebase_admin.auth.create_user(email=...)`, then get an ID token by POSTing to `http://$FIREBASE_AUTH_EMULATOR_HOST/identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=fake`.
  - `test_allowed_email_gets_a_session_cookie(raw_client)`
  - `test_other_emails_are_refused(raw_client)`: 403, no cookie.
  - `test_api_without_a_cookie_is_401(raw_client)`: GET `/api/drafts`.
  - `test_cross_site_writes_are_refused(raw_client)`: with a cookie, a PATCH with `Origin: https://evil.example` gets 403.
  - `test_people_only_see_their_own_drafts(fs)`: drafts for `a`; a client as `b` sees an empty list, and `GET /api/drafts/{a_id}` is 404.
  - `test_oauth_callback_must_come_back_to_the_same_person(...)`: a state made for `a`, callback as `b`, ends in `failed`.
  - `test_callback_accepts_the_cookie_on_a_plain_get(...)`: no Origin header, 303 to `connected` with mocked token exchange.
  - `raw_client` is a TestClient without the `current_db` override.
- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3:** Implement. Under the emulator (`FIREBASE_AUTH_EMULATOR_HOST` set), the cookie's `secure` flag is off. `docker-compose.dev.yml` sets `HUB_URL` to the Vite dev server's origin, so the Origin check passes locally.
- [ ] **Step 4:** Run TEST. Expected: PASS.
- [ ] **Step 5:** Commit `feat: Firebase sign-in with session cookies; every API call scoped to the signed-in person` and push.

### Task 11: Frontend sign-in, string IDs, quieter polling

**Files:**
- Modify: `frontend/package.json` (add `firebase`), `frontend/src/api/client.ts`, `frontend/src/api/hooks.ts`, `frontend/src/App.tsx` (or the router root)
- Create: `frontend/src/lib/firebase.ts`, `frontend/src/components/AuthGate.tsx`, `frontend/.env.development`, `frontend/.env.production`
- Test: `frontend/src/components/AuthGate.test.tsx`

**Interfaces:**
- Produces:
  - `firebase.ts`: `getAuthClient()` and `usingEmulators: boolean` (from `import.meta.env.VITE_FIREBASE_EMULATORS === "1"`, which calls `connectAuthEmulator(auth, "http://localhost:9099")`). Config comes from `VITE_FIREBASE_API_KEY`, `VITE_FIREBASE_AUTH_DOMAIN`, `VITE_FIREBASE_PROJECT_ID` and `VITE_FIREBASE_APP_ID`. `.env.production` holds the real web config (not secret; filled in Task 14); `.env.development` uses `demo-fid-affiliate-hub` with emulators on.
  - `AuthGate`:
    - On mount it calls `GET /api/session`. If it gets 401, it shows "Entrar com Google" (`signInWithPopup` with `GoogleAuthProvider`, then `POST /api/session` with `getIdToken()`).
    - Only when `usingEmulators`, it also shows "Usuário de teste", which signs in with the emulator's fake Google credential for `thiago.mastini@gmail.com` (the my-bank `testUser` pattern; the dev `ALLOWED_EMAILS` includes it).
    - A 403 shows "Este e-mail não tem acesso ao hub."
    - It renders children once signed in. A "Sair" item in the header calls `DELETE /api/session`.
  - `client.ts`: any 401 response sends the app back to the gate.
  - Draft, product and niche ID types become `string`. Media URLs are `/api/media/${draftId}/${file}`.
  - `useJobs` and `useJobRuns`: `refetchInterval: (q) => anyRunning(q.state.data) ? 10_000 : false`, plus `refetchOnWindowFocus: true`.

- [ ] **Step 1: Write the failing tests.**
  - `shows the Google button when the session check returns 401`
  - `shows the test-user button only with emulators`
  - `shows the no-access message on 403`
  - `polling stops when no job is running`: a hook test with mocked data.
- [ ] **Step 2:** Run FTEST. Expected: FAIL.
- [ ] **Step 3:** Implement. Fix every type error that `tsc -b` raises from the string IDs.
- [ ] **Step 4:** Run FTEST. Expected: PASS.
- [ ] **Step 5:** Commit `feat(frontend): Google sign-in gate, emulator test user, string IDs, polling only while jobs run` and push.

### Task 12: Retention

**Files:**
- Modify: `backend/app/scheduler.py` (new job `cleanup`, cron `30 4 * * *`), `backend/app/store/drafts.py`, `backend/app/store/jobs.py`
- Test: `backend/tests/test_retention.py`

**Interfaces:**
- Produces:
  - `cleanup(db, now) -> int`: deletes rejected and expired drafts with `created_at < now - 90d`, along with their posts, LLM calls and media folder, plus `jobRuns` and `llmCalls` older than 30 days. It works in batches of 400 and returns the number of docs deleted.
  - Index `("drafts", (("status","ASCENDING"),("created_at","ASCENDING")))`, already declared in Task 5.

- [ ] **Step 1: Write the failing tests.**
  - `test_old_rejected_drafts_and_their_files_are_removed(db, tmp_path)`
  - `test_published_drafts_are_kept(db)`
  - `test_logs_older_than_30_days_are_removed(db)`
- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run TEST. Expected: PASS.
- [ ] **Step 5:** Commit `feat: 90-day cleanup of rejected drafts, 30-day logs` and push.

### Task 13: Remove SQLite

**Files:**
- Delete: `backend/app/models.py`, `backend/app/db.py`, `backend/migrations/`, `backend/alembic.ini`, `backend/tests/test_models.py`, and the SQLite fixtures in `conftest.py`.
- Modify:
  - `backend/pyproject.toml` (remove `sqlalchemy` and `alembic`) and `uv.lock`;
  - `backend/app/main.py` (no migrations);
  - `backend/app/config.py` (remove `database_url`; add `google_application_credentials` for documentation only, since firebase-admin reads the environment variable itself);
  - `docker-compose.yml`: mount `/opt/apps/affiliate_hub/firebase-sa.json:/run/secrets/firebase-sa.json:ro`, set `GOOGLE_APPLICATION_CREDENTIALS` to that path, set `GOOGLE_CLOUD_PROJECT=fid-affiliate-hub`, and keep the `/data` volume for media and bio items.
- Test: TEST and FTEST.

- [ ] **Step 1:** `grep -rn "sqlalchemy\|alembic\|Session\b\|session\." backend/app backend/tests`. Expected: no hits except the word "session" in auth code.
- [ ] **Step 2:** Delete and modify as listed.
- [ ] **Step 3:** Run TEST and FTEST. Expected: all pass. Write down the total test count.
- [ ] **Step 4:** Commit `chore: remove SQLite, SQLAlchemy and Alembic` and push.

### Task 14: Production cut-over (with Thiago)

Nothing here is code. Each step needs the result it names.

- [ ] **Step 1: Firestore database.** `firebase firestore:databases:create "(default)" --location southamerica-east1 --project fid-affiliate-hub`. Expected: created. Then check that the console's usage page shows the Spark free quota.
- [ ] **Step 2: Rules and indexes.** `firebase deploy --only firestore --project fid-affiliate-hub`. Expected: deploy complete, and the indexes show "Enabled" in the console.
- [ ] **Step 3: Authentication.**
  - Turn it on with Google sign-in.
  - Add `hub.fiders.com.br` to the authorized domains.
  - Register the web app with `firebase apps:create web "hub" --project fid-affiliate-hub`, then `firebase apps:sdkconfig web <appId>`, and put the values in `frontend/.env.production`. Commit.
  - Thiago does the Google sign-in provider and consent screen steps in the console, because they involve Google's terms.
- [ ] **Step 4: Service account key.**
  - Thiago creates a key for the Firebase Admin SDK service account (console → Project settings → Service accounts).
  - He copies it to the server with `scp` to `/opt/apps/affiliate_hub/firebase-sa.json`.
  - `chown 10001`, `chmod 400`. It never goes through chat.
- [ ] **Step 5: Server settings.** Add `ALLOWED_EMAILS=<Thiago's email>` to `.env` with the existing `read -rsp` command pattern.
- [ ] **Step 6: Deploy and sign in.** `gh workflow run deploy.yml --ref main`, then `gh run watch`. Expected: green. Thiago signs in, and `/api/session` returns his email.
- [ ] **Step 7: Settings and connections.** Thiago re-enters his niches, schedules, posting hours and AI settings, and connects TikTok again (and Instagram/YouTube once their keys exist). Check the OAuth return with the cookie (Review Focus 4).
- [ ] **Step 8: Old database.** Once Thiago confirms the hub works, archive the old `hub.db` volume file to `/opt/apps/affiliate_hub/backup/`. Don't delete it.
- [ ] **Step 9: 24 hours later.** Check Firestore usage in the console. Expected: under 60% of the free reads and writes (Review Focus 5).
