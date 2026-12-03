# Back to a local SQLite database Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Move all of the hub's data from Firestore into one SQLite file on the server, and delete every draft's photos and videos 90 days after its newest post.

**Architecture:** A small document layer (`app/store/docs.py`) offers the subset of the Firestore client API the code calls today, backed by Python's `sqlite3`. One table per collection, each row `(uid, id, data JSON)`, with expression indexes on queried fields. Every Firestore import moves to that layer; a one-off script copies today's data across.

**Tech Stack:** Python 3.12 stdlib `sqlite3` (WAL), FastAPI, firebase-admin (sign-in only), React/TanStack Query frontend, pytest.

**Spec:** `docs/superpowers/specs/2026-12-03-local-sqlite-design.md`

## Global Constraints

- No new dependency: `sqlite3` from the standard library only. No ORM, no migration tool.
- File: setting `DATABASE_PATH`, default `<DATA_DIR>/store.db`. *(Changed during execution: `/data/hub.db` is the old pre-Firestore SQLAlchemy file and is never touched.)*
- Every connection: `PRAGMA journal_mode=WAL`, `synchronous=NORMAL`, `busy_timeout=5000`, `foreign_keys=OFF`; one connection per thread.
- Table shape: `CREATE TABLE IF NOT EXISTS <name> (uid TEXT NOT NULL, id TEXT NOT NULL, data TEXT NOT NULL, PRIMARY KEY (uid, id)) WITHOUT ROWID`. Shared tables use `uid = ''`.
- Datetimes in JSON: UTC ISO-8601, always `YYYY-MM-DDTHH:MM:SS.ffffff+00:00`; naive datetimes are UTC.
- Decimals keep the store's existing `encode`/`decode` encoding.
- Field names in queries only from code: reject anything outside `[A-Za-z0-9_.]`. Values always bound as parameters.
- A missing field never matches a filter; `order_by(field)` leaves out documents without the field (Firestore-faithful).
- New document ids: random 20 characters from `[A-Za-z0-9]`, like Firestore.
- Firebase sign-in stays (`google-cloud-firestore` stays installed only for the one-time copy); `firebase_app()` takes the project id from `GOOGLE_CLOUD_PROJECT`.
- The app never reads from both stores: the switch ships in one deploy, and the one-time copy runs at its first start.
- Media rule: a draft's media folder is deleted when its newest post (bot or by hand) is more than 90 days old, or its `created_at` when it has no post; pending, approved and failed drafts keep files. `media` is emptied and `media_removed_at` set. Dashboard line: "Fotos e vídeos apagados após 90 dias".
- Commit and push to `main` after each task (AGENTS.md). Deploy only when Thiago says so.

## Review Focus

1. A job thread and an API request writing at the same moment: both succeed, no "database is locked". → Task 2, `test_two_threads_write_at_once`.
2. Datetimes from other time zones and naive ones: stored as UTC, compared and sorted correctly. → Task 2, `test_datetimes_compare_in_utc_whatever_their_zone`.
3. `in` with an empty list or more than 30 values: empty matches nothing, long lists work. → Task 2, `test_in_with_empty_and_long_lists`.
4. The copy failing halfway, or the app restarting after it: a failure leaves the file empty (and the deploy rolls back); a restart never copies twice. → Task 4, `test_a_failed_copy_leaves_the_file_empty`, `test_import_runs_once_and_only_when_switched_on`.
5. A draft whose media folder is already gone when the 90 days pass: no crash, the record is still updated. → Task 1, `test_a_missing_folder_is_fine`.

---

### Task 1: No files after 90 days

Ships on Firestore today and keeps working after the switch (it uses the store, not Firestore directly).

**Files:**
- Modify: `backend/app/store/records.py` (Draft: `media_removed_at: datetime | None = None`)
- Modify: `backend/app/store/posts.py` (add `newest_by_draft`)
- Modify: `backend/app/store/drafts.py` (add `with_old_media`)
- Modify: `backend/app/jobs/retention.py` (`cleanup` calls `remove_old_media`)
- Modify: `backend/app/api/drafts.py` (`draft_dict` adds `"media_removed_at"`)
- Modify: `frontend/src/api/client.ts` (Draft: `media_removed_at: string | null`), `frontend/src/pages/Drafts.tsx` (`MediaPanel`)
- Test: `backend/tests/test_retention.py`

**Interfaces:**
- Produces: `posts.newest_by_draft(db: Db, draft_ids: list[str]) -> dict[str, datetime]` (newest `published_at` per draft; chunk `in` queries by 30); `drafts.with_old_media(db: Db) -> list[Draft]` (status `published`, `rejected` or `expired`, non-empty `media`, no `media_removed_at`; filter the last two in Python); `retention.remove_old_media(db: Db, now: datetime) -> int` (drafts whose files were removed).

- [ ] **Step 1: Write the failing tests** in `tests/test_retention.py`:

```python
def test_files_go_90_days_after_the_newest_post_and_the_draft_stays(person, tmp_path): ...
    # published draft with media/a.jpg on disk, posts at now-100d and now-95d -> removed;
    # assert folder gone, draft.media == [], draft.media_removed_at == NOW, text/headline unchanged, posts unchanged
def test_a_recent_hand_shared_post_keeps_the_files(person): ...
    # published draft created 200 days ago, last_published_at None, a post copied by hand 10 days ago -> kept
def test_a_draft_without_posts_counts_from_its_creation(person): ...
    # rejected draft kept by cleanup (shared=True), created 91 days ago, no posts -> files removed
def test_open_drafts_keep_their_files_however_old(person): ...
    # pending, approved, failed drafts created 400 days ago with media -> untouched
def test_a_missing_folder_is_fine(person): ...
    # media list non-empty but folder never existed -> no error, media emptied, media_removed_at set
def test_cleanup_reports_removed_media(person): ...
    # cleanup(db, NOW) runs remove_old_media; its log says "Removed the photos and videos of 1 drafts"
```

- [ ] **Step 2: Run** `docker compose -f docker-compose.dev.yml exec -T backend sh -c "uv run pytest -q -p no:cacheprovider tests/test_retention.py"` — Expected: the new tests FAIL (no `remove_old_media`).
- [ ] **Step 3: Implement** `newest_by_draft`, `with_old_media`, `remove_old_media` (per draft: `shutil.rmtree(media_root(db.uid) / d.id, ignore_errors=True)`, then `drafts.update(db, d, "media", "media_removed_at")`), call it from `cleanup` and log the count. Add `"media_removed_at": d.media_removed_at` to `draft_dict`.
Nothing public points at these files: the link page shows `post.image_url`, which comes from the draft's `image_url`, set from Shopee's product image (`jobs/drafting.py`, `api/drafts.py`); media files only go to Instagram/Threads at posting time. No fallback needed.
- [ ] **Step 4: Frontend:** in `MediaPanel`, when `draft.media_removed_at` is set, render `<p className="text-sm text-muted">Fotos e vídeos apagados após 90 dias.</p>` instead of `<DraftMediaPanel>`. Add the field to the `Draft` type and any test fixtures that build a Draft.
- [ ] **Step 5: Run** backend `tests/test_retention.py tests/test_media.py tests/test_api.py` and frontend `npx tsc -b && npx vitest run && npx oxlint` — Expected: all pass, oxlint only the 6 known warnings.
- [ ] **Step 6: Commit and push:** `git commit -m "Keep only data after 90 days: a draft's photos and videos go 90 days after its newest post"`.

### Task 2: The document layer on SQLite

**Files:**
- Create: `backend/app/store/docs.py`
- Test: `backend/tests/test_docs.py`

**Interfaces:**
- Produces (all in `app.store.docs`):
  - `Client(path: str | Path)`; `.collection(name) -> CollectionRef` (shared, uid `''`); `.batch() -> Batch`; `.transaction() -> Transaction`; `.get_all(refs: list[DocumentRef]) -> Iterator[Snapshot]`; `.recursive_delete(ref: DocumentRef) -> None` (a `users` doc: its row and every row with that uid in every table); `.ensure_schema() -> None` (tables listed in `TABLES` and `INDEXES`).
  - `CollectionRef`: `.document(id: str | None = None) -> DocumentRef`; `.where(filter: FieldFilter) -> Query`; `.order_by(field, direction=Query.ASCENDING) -> Query`; `.limit(n) -> Query`; `.select(fields) -> Query` (may return whole rows); `.stream() -> Iterator[Snapshot]`; `.get() -> list[Snapshot]`; `.count() -> Aggregation` where `.get()[0][0].value` is an int; `.list_documents() -> list[DocumentRef]`. `Query` has the same chainable methods.
  - `DocumentRef`: `.id`; `.get(transaction=None) -> Snapshot`; `.set(data: dict, merge: bool = False)`; `.update(fields: dict)` (raises `NotFound` when missing, like Firestore); `.delete()`; `.collection(name) -> CollectionRef` (only on `users/{uid}`: the per-person table).
  - `Snapshot`: `.id`, `.exists`, `.reference`, `.to_dict() -> dict | None` (datetimes decoded), `.get(field)`.
  - `Batch`: `.set/.update/.delete` then `.commit()` in one transaction. `Transaction`: used by `transactional(fn)` as `fn(tx)`, runs `BEGIN IMMEDIATE … COMMIT`, `tx.set(ref, data, merge=...)`.
  - `FieldFilter(field, op, value)` with ops `==`, `!=`, `<`, `<=`, `>`, `>=`, `in`; `Query.ASCENDING`, `Query.DESCENDING`; sentinels `DELETE_FIELD`, `ArrayUnion(values)`, `ArrayRemove(values)`, `Increment(n)`; exception `NotFound` (re-export `google.api_core.exceptions.NotFound` so existing `except NotFound` keeps working).
  - `TABLES: tuple[str, ...]` = per-person `products, drafts, posts, conversions, jobRuns, jobs, llmCalls, categories, niches, private`; shared `users, shopee_categories, oauthStates`.

- [ ] **Step 1: Write the failing tests** in `tests/test_docs.py` against `Client(tmp_path / "t.db")`:

```python
def test_set_get_update_delete_round_trip(): ...          # Decimal-encoded dicts, nested maps, lists, None
def test_merge_set_and_delete_field(): ...                # set({"settings": {"a": 1}}, merge=True) twice; DELETE_FIELD drops a key
def test_update_a_missing_document_raises_not_found(): ...
def test_filters_each_op_and_missing_fields_never_match(): ...
def test_order_by_leaves_out_documents_without_the_field(): ...
def test_order_limit_and_count(): ...                     # count().get()[0][0].value
def test_in_with_empty_and_long_lists(): ...              # [] -> nothing; 45 values -> all matches
def test_datetimes_compare_in_utc_whatever_their_zone(): ...  # -03:00, naive, UTC values; >= filter and order agree; to_dict gives aware UTC
def test_array_union_remove_and_increment(): ...
def test_people_never_see_each_other(): ...               # users/a/drafts vs users/b/drafts with the same id
def test_post_seq_transaction_under_two_threads(): ...    # 2 threads x 50 bumps -> 100, no duplicates
def test_two_threads_write_at_once(): ...                 # job-like writer and API-like writer, 200 writes each, no OperationalError
def test_get_all_and_list_documents_and_recursive_delete(): ...
def test_field_names_from_requests_are_refused(): ...     # FieldFilter("a;drop", "==", 1) raises ValueError
def test_new_ids_look_like_firestore_ids(): ...           # 20 chars, [A-Za-z0-9]
```

- [ ] **Step 2: Run** `... uv run pytest -q -p no:cacheprovider tests/test_docs.py` — Expected: FAIL (module missing).
- [ ] **Step 3: Implement `docs.py`.** Filters/sorts compile to `json_extract(data, '$.<field>')`; datetimes in values become the fixed ISO string before binding and before `json.dumps`; `to_dict` turns strings matching `^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{6}\+00:00$` back into aware datetimes. `ArrayUnion`/`ArrayRemove`/`Increment`/`DELETE_FIELD`/merge are read-modify-write inside `BEGIN IMMEDIATE`. Tables are also created lazily on first use (cache the names) so tests need no setup.
- [ ] **Step 4: Run** the same command — Expected: PASS.
- [ ] **Step 5: Commit and push:** `git commit -m "Add a small Firestore-shaped document layer on SQLite"`.

### Task 3: Switch the app to SQLite

**Files:**
- Modify: `backend/app/config.py` (`database_path: str | None = None`; effective path `database_path or f"{data_dir}/hub.db"`)
- Modify: `backend/app/auth.py` (`get_firestore` → `get_db() -> docs.Client`, lru-cached; `firebase_app` uses `os.environ["GOOGLE_CLOUD_PROJECT"]`; type hints)
- Modify: `backend/app/main.py` (lifespan calls `client.ensure_schema()` first)
- Modify: every module importing `google.cloud.firestore` / `firestore_v1`: `app/api/session.py`, `app/scheduler.py`, `app/jobs/ingest.py`, `app/services/{bio,categories,demo,media}.py`, `app/store/{base,catalog,categories,drafts,jobs,posts,users}.py` — import from `app.store.docs` instead; `firestore.Client` hints become `docs.Client`; callers of `get_firestore` use `get_db`.
- Modify: `backend/tests/conftest.py` (`fs` fixture returns `docs.Client(tmp_path / "hub.db")`; drop the emulator wipe), `tests/test_store_core.py` (replace the `firestore.indexes.json` test with one asserting every queried field has an entry in `docs.INDEXES`), `tests/test_copywriter.py` (import from `app.store.docs`)
- Delete: `backend/scripts/write_indexes.py`, `backend/scripts/migrate_niches.py`, `backend/tests/test_migrate_niches.py` (the niches move already ran in production; its data is copied by Task 4 anyway)

**Interfaces:**
- Consumes: Task 2's `app.store.docs` API.
- Produces: `app.auth.get_db() -> docs.Client` (FastAPI dependency replacing `get_firestore`; tests override it the way they overrode `get_firestore`).

- [ ] **Step 1: Swap the fixture first** (conftest `fs` → SQLite) and run the full suite: `... uv run pytest -q -p no:cacheprovider -x` — Expected: failures (imports still Firestore). This is the failing state.
- [ ] **Step 2: Move every import and hint** listed above; rename `get_firestore` → `get_db` everywhere (`grep -rn get_firestore backend` returns nothing afterwards).
- [ ] **Step 3: Run the full suite** — Expected: all pass. Where a test fails on a Firestore-only behavior, fix the layer (Task 2's tests get a new case) rather than the test, unless the test asserted Firestore itself (indexes file, emulator).
- [ ] **Step 4: Check nothing still reaches Firestore:** `grep -rn "google.cloud\|firestore_v1" backend/app backend/tests` — Expected: only `google.api_core.exceptions` inside `docs.py` (Task 4 adds a lazy import in `firestore_import.py`).
- [ ] **Step 5: Commit and push:** `git commit -m "Run the hub on SQLite: the store uses the local document layer, tests need no emulator"`.

### Task 4: Copy Firestore's data at the first start

**Ruling (deviation from the spec's runbook):** the deploy key only runs the VPS updater (fetch, build, health check, roll back on failure); it can't stop the container or run a one-off command. So the copy runs inside the app's startup, once, when `store.db` holds no users and `IMPORT_FROM_FIRESTORE` is on. If the copy fails (quota, count mismatch), startup fails, the health check fails and the updater rolls back to the Firestore image. Nothing is half-copied, because the copy is one transaction.

**Files:**
- Create: `backend/app/store/firestore_import.py`
- Modify: `backend/app/config.py` (`import_from_firestore: bool = False`), `backend/app/main.py` (lifespan: after `ensure_schema()`, before seeding shared categories, call `import_if_empty`), `docker-compose.yml` (`IMPORT_FROM_FIRESTORE: "1"`, with a comment that Task 6's follow-up removes it)
- Test: `backend/tests/test_firestore_import.py`

**Interfaces:**
- Consumes: `docs.Client`, `docs.TABLES`.
- Produces: `copy(source, target: docs.Client) -> dict[str, int]` (table → documents copied; raises `RuntimeError` if any table's count differs from the source's); `import_if_empty(target: docs.Client, settings: Settings) -> None` (no-op unless the setting is on and `users` is empty; builds `google.cloud.firestore.Client()` only then, a lazy import; logs each table's count).

- [ ] **Step 1: Write the failing tests** with a small fake source (dict-backed objects offering `collections()`, `collection(name).stream()`, `collection("users").list_documents()`, `DocumentReference.collections()`, snapshots with `id`/`to_dict()` and Firestore-style aware datetimes):

```python
def test_every_document_lands_in_its_table_with_its_id(): ...
    # users/u1 (settings, post_seq), users/u1/drafts/d1 (Decimal-encoded price, media list, created_at -03:00),
    # users/u1/posts/7, shopee_categories/100636 -> same ids; drafts.get / posts / users load the same records, datetimes UTC
def test_counts_are_returned_per_table(): ...
def test_a_failed_copy_leaves_the_file_empty(): ...
    # a source whose 3rd stream raises -> copy raises, every table in target is empty
def test_import_runs_once_and_only_when_switched_on(monkeypatch): ...
    # setting off -> source never built; on + users empty -> copied; on + users present -> source never built
```

- [ ] **Step 2: Run** `... uv run pytest -q -p no:cacheprovider tests/test_firestore_import.py` — Expected: FAIL (module missing).
- [ ] **Step 3: Implement** `copy` inside one `BEGIN IMMEDIATE` transaction: every top-level collection from `source.collections()` except `users` into its table with uid `''`, each `users` doc into `users`, then each user's subcollections (`ref.collections()`) into the table of the same name with that uid. Values go through the layer's normal set path, so timestamps get the fixed ISO format.
- [ ] **Step 4: Run** the same command, then the full suite — Expected: PASS.
- [ ] **Step 5: Commit and push:** `git commit -m "Copy Firestore's data into SQLite on the first start, or fail the deploy"`.

### Task 5: Dev, tests and config without the Firestore emulator

**Files:**
- Modify: `docker-compose.dev.yml` (drop `FIRESTORE_EMULATOR_HOST`, the indexes/rules mounts and the Firestore emulator; keep the Auth emulator), `firebase.json` (remove the `firestore` keys and its emulator port), `test.sh` (`--only auth`), `docker-compose.yml` (comment: the Firebase key is now only for sign-in and the one-time copy; `DATABASE_PATH` defaults to `/data/store.db`)
- Modify: `docs/superpowers/specs/2026-12-02-multi-user-firebase-design.md` (one line at the top: data moved to SQLite, see `2026-12-03-local-sqlite-design.md`)
- Delete: `firestore.rules`, `firestore.indexes.json`, `firestore-debug.log`

- [ ] **Step 1: Apply the changes; recreate the dev stack:** `docker compose -f docker-compose.dev.yml up -d --build --remove-orphans` — Expected: backend answers `curl -s localhost:8000/api/health` with 200; no Firestore emulator running.
- [ ] **Step 2: Run the full backend suite and the frontend checks** — Expected: all pass, 6 known oxlint warnings.
- [ ] **Step 3: Browser check in dev:** sign in with "Usuário de teste", run Buscar ofertas and Criar rascunhos, open Produtos, Rascunhos, Publicados, Rotinas — Expected: data shows, sidebar counts show, no console errors; `data/store.db` exists in the backend container.
- [ ] **Step 4: Commit and push:** `git commit -m "Dev and tests run without the Firestore emulator"`.

### Task 6: Switch production over (only when Thiago says to deploy)

Needs Firestore's daily quota available (after 08:00 UTC on a day the hub hasn't burned it).

- [ ] **Step 1: Deploy:** `gh workflow run deploy.yml --ref main`, then watch the run — Expected: success. The updater log shows the import's per-table counts (from `docker logs`, or ask Thiago to check them on the server).
- [ ] **Step 2: Check the live site:** sign-in, Produtos, Rascunhos (sidebar counts as before), Publicados, Rotinas, the link page — Expected: same data as before the switch, no errors.
- [ ] **Step 3: If the run failed and rolled back:** read the log; the Firestore image is serving again and `store.db` is empty, so fix and redeploy. If it rolled back *after* a successful copy (a later health check failed), `store.db` holds a stale copy and the next start would skip the import: Thiago deletes `/data/store.db*` (never `hub.db`, the old backup) on the server before the retry.
- [ ] **Step 3b: Right after the first good start:** remove `IMPORT_FROM_FIRESTORE` from `docker-compose.yml` and deploy again (a marker row already stops a second copy; this removes the Firestore read path from startup). Before Step 1, confirm with Thiago that the VPS updater stops the old container before starting the new one, rolls back on a failed health check, and waits long enough for the copy (~2,000 documents); a failing copy under `restart: unless-stopped` re-reads Firestore on every restart.
- [ ] **Step 4: A week later (follow-up, not now):** remove `firestore_import.py` and its test; Firestore's data can be deleted in the Firebase console.
