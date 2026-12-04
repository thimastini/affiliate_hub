# Back to a local database: SQLite instead of Firestore

## Why

On 2026-12-03 the hub ran out of Firestore's free daily read quota (50,000 reads) at 22:24 UTC. Every page and
job failed with "429 Quota exceeded" until midnight Pacific. The multi-user design
(`2026-12-02-multi-user-firebase-design.md`) named exactly this as its anti-goal, and its fallback was "Firebase login
only; keep SQLite". With 1,000 people the hub would need roughly 10 GB after a year (estimate of 2026-12-03), which
one SQLite file on the server handles easily, with reads costing nothing.

Thiago asked to switch back and left the choice of how to the builder. Off-server backups: none for now (his call).

## Goals

- All data the hub keeps (people, settings, secrets, categories, products, drafts, posts, conversions, job runs, AI
  call records, OAuth states, Shopee's shared category list) lives in one SQLite file on the server's existing data
  volume.
- No daily quotas and no per-read cost: pages can refresh as often as they need.
- Startup never depends on a remote database: the site comes up even when Google is down.
- Today's data moves across once, with nothing lost.
- Tests run without the Firestore emulator, and faster.
- After 90 days only data is kept, never files: published drafts lose their photos and videos too (Thiago's call,
  2026-12-03; today only rejected and expired drafts lose them).

## Non-goals

- Firebase sign-in stays (Google login, ID-token checks, the Auth emulator for local test accounts). It has no daily
  read quota and isn't part of the problem. Firebase Messaging stays too, if used.
- Photos, videos, the link-page files and the click log already live on disk; they don't move.
- No relational redesign of the data model, no ORM, no migration tool.
- No off-server backups yet.
- No second app process or server: the scheduler keeps running inside the one app process.

## Anti-goals

- Losing or changing any stored data in the move (a draft's copy, media list, prices, post numbers, secrets).
- Two writers corrupting the file, or "database is locked" errors under normal use (jobs in threads while people use
  the dashboard).
- A half-switched state where some data is read from Firestore and some from SQLite.

## Constraints

- One server (the VPS), one container, one process; API requests run in FastAPI's thread pool and jobs in
  APScheduler threads, so access is multi-threaded within one process.
- Data stays per person: every per-person read and write is scoped by `uid`, as the `Db(client, uid)` store does today.
- The image runs as uid 10001 with `/data` on the `affiliate_hub_data` volume, which survives deploys.
- Python's built-in `sqlite3` only: no new dependency.
- 865 backend tests exist; most go through the store functions and fixtures (`fs`, `db`, `person`, `client`).

## Approaches considered

1. **SQLite, one table per collection, each record kept as JSON, with indexes on the fields queried.** The records
   are already dataclasses dumped to dicts and loaded back, so they map one-to-one onto rows. The store keeps its
   functions; services and tests barely change. No ORM, no migrations: a new field needs no schema change.
   **Chosen** (builder's call, as asked).
2. **SQLite with full relational tables, like before** (SQLAlchemy and Alembic back). A cleaner schema, but every
   query is rewritten, two dependencies return, and the model has changed too much since to revive the old one.
3. **PostgreSQL in its own container.** Pays off only with several processes or servers; today it adds a service and
   its upkeep for nothing. Option 1 stays plain SQL, so moving to Postgres later stays open.

## Design

### The file

- `/data/hub.db` (path from a new setting `DATABASE_PATH`, default `<DATA_DIR>/hub.db`).
- Each connection sets `PRAGMA journal_mode=WAL`, `synchronous=NORMAL`, `busy_timeout=5000`, `foreign_keys=OFF`.
- One connection per thread (`threading.local`), opened lazily, `check_same_thread=False` not needed.
- WAL lets readers run while one writer writes; the busy timeout absorbs short write overlaps between a job thread
  and an API request.

### Tables

Every table has the same shape:

```sql
CREATE TABLE IF NOT EXISTS <name> (
  uid  TEXT NOT NULL,   -- '' for shared tables
  id   TEXT NOT NULL,   -- the Firestore document id today (post numbers as text)
  data TEXT NOT NULL,   -- the document as JSON
  PRIMARY KEY (uid, id)
) WITHOUT ROWID;
```

- Per person (today `users/{uid}/<col>`): `products`, `drafts`, `posts`, `conversions`, `jobRuns`, `jobs`,
  `llmCalls`, `categories`, `private`, plus any other subcollection the code uses (the builder lists them from
  `db.col(...)` calls).
- Shared (today top-level): `users` (uid as id, the user document with its `settings` map and `post_seq`),
  `shopee_categories`, `oauthStates`, and any other top-level collection found in `client.collection(...)` calls.
- Tables are created at startup with `CREATE TABLE IF NOT EXISTS`; indexes with `CREATE INDEX IF NOT EXISTS`.

### Values in JSON

- Decimals keep today's encoding (`{"__dec__": "12.90"}` or whatever `DEC` is), so `encode`/`decode` keep working.
- Datetimes are stored as UTC ISO-8601 strings in one fixed format (`2026-12-03T22:24:02.195756+00:00`, always with
  microseconds and `+00:00`), so string order equals time order in comparisons and `ORDER BY`. `encode` writes them,
  `decode` turns them back into aware `datetime`s. Naive datetimes are treated as UTC, as today.
- Everything else is plain JSON.

### The document layer (`app/store/docs.py`)

A small layer with the subset of Firestore's client API the code uses today, so store modules and the ~22 modules
outside the store change only their imports. It is not a general emulator: only what the code calls.

- `Client`: `collection(name)` for shared tables, `batch()`, `transaction()`.
- `Db.col(name)` and `Db.user_ref()` keep working on top of it (`user_ref()` is the person's row in `users`).
- Collection: `document(id=None)` (new random 20-character id when none, like Firestore), `where(filter=FieldFilter(field, op, value))`
  with ops `==`, `!=` if used, `<`, `<=`, `>`, `>=`, `in`; `order_by(field, direction=...)`; `limit(n)`;
  `select(fields)` (may return full rows: it was a cost saving on Firestore); `stream()`; `count().get()` returning
  the same nested shape callers read today (`[0][0].value`); `list_documents()`.
- Document: `get()` returning a snapshot with `.id`, `.exists`, `.to_dict()`, `.get(field)`, `.reference`;
  `set(data, merge=False)`; `update(fields)` (dotted paths if used); `delete()`.
- Special values the code uses: `DELETE_FIELD` (in `merge` sets and updates), `ArrayUnion`/`ArrayRemove` (draft media,
  applied inside one write transaction so concurrent uploads aren't lost), `Increment` (a draft's `ai_cost`, same
  way), `transactional` for `post_seq` (implemented as `BEGIN IMMEDIATE … COMMIT`).
- Other calls found: `get_all` (several documents by id, `catalog.py`) and `recursive_delete` (deleting a person's
  account, `services/account.py`: all their rows in every table plus their `users` row).
- Filters and sorts on a field translate to `json_extract(data, '$.<field>')`. Values are bound as parameters; field
  names come only from code, never from requests (the layer rejects anything but `[A-Za-z0-9_.]`).
- A missing field never matches a filter, as in Firestore (`json_extract` is NULL). `order_by(field)` leaves out
  documents without that field, exactly like Firestore (the layer adds `IS NOT NULL` itself), because the callers and
  the 865 tests were written against that. *(Builder's call.)*

`FieldFilter`, `Query.DESCENDING`, `DELETE_FIELD`, `ArrayUnion`, `ArrayRemove`, `transactional` are exported from
`app.store.docs`; every `from google.cloud import firestore` / `google.cloud.firestore_v1` import in the app moves
there. Type hints `firestore.Client` become `docs.Client`.

### Indexes

Expression indexes on `(uid, json_extract(data, '$.<field>'))` for each field filtered or sorted on today: products
(`category_id`, `score`, `price_num`, `pinned`, `updated_at`, `program`), drafts (`status`, `created_at`,
`scheduled_for`, `shared`, `channel`), posts (`published_at`, `sub_id`, `draft_id`, `channel`), conversions
(`ordered_at`), jobRuns (`started_at`, `job_name`), llmCalls (`created_at`, `pool`, `ok`, `billed`), users (`email`),
oauthStates (`at`). Composite pairs from `firestore.indexes.json` get matching two-field expression indexes. At this
size most queries would be fast without them; they keep 1,000 people fast.

### Startup

- `get_firestore()` is replaced by `get_db()` (same role: one process-wide client), built from `DATABASE_PATH`.
  FastAPI dependencies (`current_db`, etc.) keep their names and shape.
- `firebase_app()` takes the Firebase project id from `GOOGLE_CLOUD_PROJECT` (already set in production and in dev),
  no longer from the Firestore client. *(Builder's call.)*
- The lifespan creates tables and indexes, then runs what it runs today (seed shared categories if empty, load job
  status, missed jobs). None of it touches the network any more.

### Moving today's data

> **Decided 2026-12-03, after the plan was built:** no data is moved. Only Thiago's test account used the hub, so the switch is a fresh start: the account is recreated at the first sign-in, connected accounts are reconnected, and new accounts number their posts from 1000 so old tracked links (`tg-12`) never credit a new post. The copy below was built and then removed.

A one-off script, `scripts/firestore_to_sqlite.py`, kept in the repo until the switch is done:

1. Reads every top-level collection and every person's subcollections through firebase-admin (about 2,000 reads
   today; run only after the quota resets).
2. Writes each document into the matching table through the same `encode` path, inside one transaction, keeping ids.
   Timestamps become the fixed ISO format; `post_seq` and settings carry over on the user row.
3. Prints counts per table on both sides and exits non-zero if any differ.
4. Refuses to run if `hub.db` already holds data, unless `--replace` is passed.

Switch-over on the server, one deploy:

1. Deploy the new image with the app stopped from serving writes: stop the container.
2. Run the script with the new image against the `affiliate_hub_data` volume
   (`docker compose run --rm affiliate_hub python -m scripts.firestore_to_sqlite`), with the Firebase key mounted as
   today. Keep a copy of the resulting file (`hub.db.migrated`) on the same volume.
3. Start the container. Check: sign-in, Produtos, Rascunhos (counts match), Publicados, Rotinas, the link page.
4. Firestore stays untouched as the way back for a week: rolling back means redeploying the previous image (writes
   made after the switch would be lost, so roll back only within hours). After a week, the Firestore data and the
   script can go.

### Tests

- The `fs` fixture becomes a fresh SQLite file in `tmp_path` per test (or `:memory:` per test if the layer allows one
  shared connection in tests); the `db`, `person` and `client` fixtures keep their names.
- Tests that read Firestore-specific behavior (the emulator, `firestore.indexes.json`, `scripts.write_indexes`) are
  removed or rewritten for SQLite.
- New tests for the document layer: each filter op, ordering with missing fields, `count`, `in` with more than 30
  values (Firestore's limit, which callers chunk around: chunking must still work), `DELETE_FIELD`,
  `ArrayUnion`/`ArrayRemove`, `post_seq` under two threads, merge sets, datetime round trips across time zones,
  Decimal round trips.
- The migration script gets a test against the Firestore emulator one last time (or a fake client): documents in,
  same records out.

### Media: no files after 90 days

Today the cleanup job deletes rejected and expired drafts older than 90 days, with their folder of photos and videos
(`media_root(uid)/<draft id>`); published drafts keep their files forever. New rule, in the same daily cleanup:

- A draft whose newest post (by the bot or copied by hand: both create a post) is more than 90 days old has its media
  folder deleted; with no post at all, the clock starts at the draft's `created_at`. The draft itself and its posts
  stay: text, copy, prices, links, numbers, commissions. *(Builder's call: `last_published_at` only counts automatic
  posts, and hand-shared drafts are the ones this rule most needs to cover.)*
- Its `media` list is emptied in the same step and a new `media_removed_at` field (on the `Draft` record and in the
  API) is set, so the dashboard shows no broken pictures. The draft view says so in one short line where its media
  would show ("Fotos e vídeos apagados após 90 dias"): the frontend change is in scope.
- Drafts that are pending, approved or failed keep their files, however old: they may still be posted.
- Rejected and expired drafts keep today's rule: after 90 days the whole draft and its files go. The ones cleanup
  keeps because their link was handed out lose their files after 90 days too, like published drafts.
- The builder checks that nothing public points at these files after 90 days (the link page uses Shopee's product
  images today, but this must be confirmed); if something does, it falls back to the product image.
- This change is independent of the database switch and can ship before it.

### Files to remove

`firestore.rules`, `firestore.indexes.json`, `scripts/write_indexes` (if it exists), the Firestore part of
`firebase.json` and of the dev emulators service (the Auth emulator stays), `FIRESTORE_EMULATOR_HOST` from
`docker-compose.dev.yml`, `firestore-debug.log`. `GOOGLE_APPLICATION_CREDENTIALS` stays in production for Auth.

## Left to the builder

- The exact list of collections, by reading every `db.col(...)` and `client.collection(...)` call.
- Whether `select()` narrows the JSON or returns whole rows (whole rows are fine).
- How caches that existed only to save reads (`_search_window`, link-page file on disk, job status in memory) are
  treated: they stay as they are; removing them is a later choice.
- The order of work, as long as the switch ships in one deploy and the app never reads from both stores.

## Risks

- **Firestore semantics the layer misses** (missing-field ordering, `in` limits, merge depth): the layer's own tests
  and the full suite catch most; the migration's count check catches lost documents.
- **Locking under load:** WAL plus a 5 s busy timeout; long jobs write in small transactions, never one transaction
  for a whole run.
- **No off-server backup** (Thiago's call): a lost or broken disk loses the data. The copy kept after migration only
  covers a bad first day.
