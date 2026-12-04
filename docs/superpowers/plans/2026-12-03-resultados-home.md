# Resultados Home Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make Resultados (`/`) a real home page: a "Hoje" strip (what needs doing, or setup steps for a new
account), confirmed vs pending commission, posts and R$ per post with change vs the previous period, and link-page
clicks on the top posts.

**Architecture:** `/api/overview` grows the period figures, and `/api/counts` grows `next_post_at`. The strip's
logic is a pure function in `frontend/src/lib/today.ts`, following the `lib/nav.ts` pattern. It reads data the
browser already loads (nav counts, jobs, settings). `Overview.tsx` renders it.

**Tech Stack:** FastAPI and the `app/store/docs.py` SQLite layer; React, TanStack Query, Tailwind v4, vitest.

**Spec:** `docs/superpowers/specs/2026-12-03-resultados-home-design.md`

## Global Constraints

- All UI copy is pt-BR, in sentence case, and matches the tone of the existing pages.
- No new dependencies and no new visual style. Reuse `Panel`, `Stat`, `Ranking`, `SetupSteps` and `PriceTag`.
- Confirmed means `status == "completed"`. Pending means any other status that isn't in `CANCELLED`.
  `confirmed + pending == total`.
- The previous period is the same number of days just before `start`. No comparison is shown when `previous_total == 0`.
- Clicks appear only when `bio.clicks(db)` returns something, which in practice means the link-page owner.
- Real posting is never switched on from the home page. The strip links to `/ajustes/publicacao`.
- Backend tests: `docker compose -f docker-compose.dev.yml exec -T backend sh -c "uv run pytest -q -p no:cacheprovider <path>"`
- Frontend checks: `docker compose -f docker-compose.dev.yml run --rm --no-deps frontend sh -c "npx tsc -b && npx vitest run && npx oxlint"`
- Many files have CRLF line endings. Keep each file's existing endings.
- Commit and push to `main` after each task. Commit messages end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **Fixture data mixed into real counts.** With sample data off, `posts` and `previous_total` must ignore
   `program == "fixture"`, as `total` already does. Pinned by `test_overview_posts_skip_fixture_unless_asked` (Task 2).
2. **Period edges in São Paulo time.** A post published at 23:30 SP on `end` counts in the period. A post at 00:10
   SP the day after does not. Pinned in `test_overview_counts_posts_in_the_period` (Task 2).
3. **No approved drafts.** `next_post_at` is `null`, and the strip shows no "Próximo post" line. Pinned by
   `test_counts_next_post_is_the_soonest_approved_draft` (Task 3) and the `todayItems` tests (Task 4).
4. **A next post on another day.** If the next post is tomorrow, the strip must not say "às 09:00" as if it were
   today. Pinned by the `formatNextPost` tests (Task 4).
5. **Clicks for posts with no clicks.** When the owner has clicks, every top post shows a number (0 included) so
   the column stays aligned. Pinned by `test_overview_adds_clicks_only_when_there_are_any` (Task 2).

---

### Task 1: Confirmed vs pending in `earnings`

**Files:**
- Modify: `backend/app/services/earnings.py`
- Test: `backend/tests/test_publishing.py` (next to the other `earnings` tests, using its `add_conv` helper)

**Interfaces:**
- Produces: `earnings(...)` returns two more keys, `"confirmed": Decimal` and `"pending": Decimal`.

- [ ] **Step 1: Write the failing test**

```python
def test_earnings_splits_confirmed_and_pending(person):
    add_conv(person, "shopee", "A", None, "3.00", status="completed")
    add_conv(person, "shopee", "B", None, "1.50", status="pending")
    add_conv(person, "shopee", "C", None, "0.50", status="unpaid")
    add_conv(person, "shopee", "D", None, "9.00", status="cancelled")
    e = earnings(person, date(2026, 12, 1), date(2026, 12, 1))
    assert e["confirmed"] == Decimal("3.00")
    assert e["pending"] == Decimal("2.00")
    assert e["confirmed"] + e["pending"] == e["total"]
```

- [ ] **Step 2: Run it and watch it fail**

Run: `... pytest -q -p no:cacheprovider tests/test_publishing.py -k confirmed_and_pending`
Expected: FAIL with `KeyError: 'confirmed'`

- [ ] **Step 3: Implement it**

Add the module constant `CONFIRMED = "completed"`. In the existing loop, after `total += c.commission`, add the
commission to `confirmed` or to `pending`. Return both values.

- [ ] **Step 4: Run all the earnings tests**

Run: `... pytest -q -p no:cacheprovider tests/test_publishing.py -k earnings`
Expected: all pass

- [ ] **Step 5: Commit and push**

`git add backend/app/services/earnings.py backend/tests/test_publishing.py`
Message: "Resultados: split commission into confirmed and pending"

---

### Task 2: Posts, the previous period and clicks in `/api/overview`

**Files:**
- Modify: `backend/app/store/posts.py` (new `count_between`)
- Modify: `backend/app/api/overview.py`
- Test: `backend/tests/test_api.py`

**Interfaces:**
- Consumes: `earnings(...)` from Task 1.
- Produces:
  - `posts.count_between(db: Db, since: datetime, until: datetime, include_fixture: bool) -> int`. It counts posts
    with `since <= published_at < until`. It skips `program == "fixture"` unless `include_fixture` is true.
  - `/api/overview` adds `"posts": int` and `"previous_total": Decimal`. Each entry in `top_posts` gains
    `"clicks": int`, but only when `bio.clicks(db)` is non-empty.

`earnings` must keep reading nothing but conversions (`test_earnings_read_no_posts`). So the post count, the
second `earnings` call for the previous period and the clicks all live in the route, not in `earnings`.

- [ ] **Step 1: Write the failing tests**

Add a helper to `test_api.py`: `conv(db, order, commission, when, sub_id=None, channel=None)`. It saves a
`Conversion` through `posts.save_conversion`, filling the other fields the way `add_conv` in `test_publishing.py`
does (`program="shopee"`, `status="completed"`). Use `datetime(..., tzinfo=SP)` for SP-local times.

```python
def test_overview_compares_with_the_previous_period(client, db):
    conv(db, "A", "4.00", datetime(2026, 11, 15, 12, tzinfo=SP))
    conv(db, "B", "2.00", datetime(2026, 10, 20, 12, tzinfo=SP))   # inside 2026-10-02..2026-10-31
    conv(db, "C", "9.00", datetime(2026, 10, 1, 12, tzinfo=SP))    # before the previous period
    body = client.get("/api/overview?start=2026-11-01&end=2026-11-30").json()
    assert Decimal(body["total"]) == Decimal("4.00")
    assert Decimal(body["previous_total"]) == Decimal("2.00")

def test_overview_counts_posts_in_the_period(client, db):
    for when in (datetime(2026, 11, 30, 23, 30, tzinfo=SP), datetime(2026, 11, 1, 0, 5, tzinfo=SP),
                 datetime(2026, 12, 1, 0, 10, tzinfo=SP), datetime(2026, 10, 31, 23, 50, tzinfo=SP)):
        posts.create(db, Post(number=0, draft_id="d", channel="telegram", published_at=when))
    assert client.get("/api/overview?start=2026-11-01&end=2026-11-30").json()["posts"] == 2

def test_overview_posts_skip_fixture_unless_asked(client, db):
    when = datetime(2026, 11, 10, 12, tzinfo=SP)
    posts.create(db, Post(number=0, draft_id="d", channel="telegram", published_at=when))
    posts.create(db, Post(number=0, draft_id="e", channel="telegram", published_at=when, program="fixture"))
    url = "/api/overview?start=2026-11-01&end=2026-11-30"
    assert client.get(url).json()["posts"] == 1
    assert client.get(url + "&include_fixture=true").json()["posts"] == 2

def test_overview_adds_clicks_only_when_there_are_any(client, db, monkeypatch):
    when = datetime(2026, 11, 10, 12, tzinfo=SP)
    conv(db, "A", "3.00", when, sub_id="tg-1000", channel="telegram")
    conv(db, "B", "1.00", when, sub_id="tg-1001", channel="telegram")
    url = "/api/overview?start=2026-11-01&end=2026-11-30"
    monkeypatch.setattr(bio, "clicks", lambda db: {})
    assert all("clicks" not in p for p in client.get(url).json()["top_posts"])
    monkeypatch.setattr(bio, "clicks", lambda db: {1000: 7})
    assert {p["post_id"]: p["clicks"] for p in client.get(url).json()["top_posts"]} == {1000: 7, 1001: 0}
```

Also update `test_overview_shape` so it lists `confirmed`, `pending`, `posts` and `previous_total`.

- [ ] **Step 2: Run them and watch them fail**

Run: `... pytest -q -p no:cacheprovider tests/test_api.py -k overview`
Expected: FAIL. The new keys are missing (`KeyError` / `AssertionError`).

- [ ] **Step 3: Implement `posts.count_between` and the route**

`count_between` filters `published_at >= encode(since)` and `< encode(until)` in the query. It selects
`["program"]` and counts in Python.

The route works out the period's UTC bounds the way `earnings` does: SP midnight of `start` up to SP midnight of
`end + 1 day`. The previous period is `start - n` to `start - 1 day`, where `n = (end - start).days + 1`. Import
`bio` as a module (`from app.services import bio`) so tests can monkeypatch `bio.clicks`.

- [ ] **Step 4: Run the overview tests, then the whole backend suite**

Run: `... pytest -q -p no:cacheprovider tests/test_api.py -k overview`, then the whole suite.
Expected: all pass (~890).

- [ ] **Step 5: Commit and push**

Message: "Resultados: posts, previous period and link-page clicks in the overview"

---

### Task 3: `next_post_at` in `/api/counts`

**Files:**
- Modify: `backend/app/store/drafts.py` (new `next_scheduled`)
- Modify: `backend/app/api/overview.py` (`counts`)
- Test: `backend/tests/test_api.py`

**Interfaces:**
- Produces:
  - `drafts.next_scheduled(db: Db) -> datetime | None`: the smallest `scheduled_for` among `approved` drafts. It
    uses `order_by("scheduled_for").limit(1)`, which skips drafts without the field.
  - `/api/counts` adds `"next_post_at": datetime | None`.

- [ ] **Step 1: Write the failing test, and update the exact-dict test**

```python
def test_counts_next_post_is_the_soonest_approved_draft(client, db):
    assert client.get("/api/counts").json()["next_post_at"] is None
    soon, later = now_utc() + timedelta(hours=1), now_utc() + timedelta(hours=3)
    for status, when in (("approved", later), ("approved", soon), ("pending", now_utc()), ("approved", None)):
        drafts.save(db, Draft(id="", product_id="p", channel="telegram", text="x", status=status, scheduled_for=when))
    assert datetime.fromisoformat(client.get("/api/counts").json()["next_post_at"]) == soon
```

`test_counts_for_the_sidebar` compares the whole dict, so add `"next_post_at": None` to its expected value. Its
`approved` draft has no `scheduled_for`.

- [ ] **Step 2: Run them and watch them fail**

Run: `... pytest -q -p no:cacheprovider tests/test_api.py -k counts`
Expected: FAIL with `KeyError: 'next_post_at'` or a dict mismatch.

- [ ] **Step 3: Implement `drafts.next_scheduled` and add the field to `counts`**

- [ ] **Step 4: Run them and watch them pass**

Expected: PASS

- [ ] **Step 5: Commit and push**

Message: "Resultados: the next scheduled post in /api/counts"

---

### Task 4: The "Hoje" logic (`lib/today.ts`)

**Files:**
- Modify: `frontend/src/api/client.ts`:
  - `Overview` gains `confirmed: Money`, `pending: Money`, `posts: number` and `previous_total: Money`.
  - `top_posts` items gain `clicks?: number`.
  - `NavCounts` gains `next_post_at: string | null`.
- Create: `frontend/src/lib/today.ts`
- Test: `frontend/src/lib/today.test.ts`. Also add `next_post_at: null` to `none` in `lib/nav.test.ts`.

**Interfaces:**
- Produces:

```ts
export interface TodayItem { key: string; text: string; to: string; tone: "todo" | "fail" | "warn" | "quiet" }
export interface SetupStep { key: "shopee" | "telegram" | "live"; done: boolean }
/** setup is non-null while Shopee or Telegram isn't set up; then it lists all three steps in order. */
export function todayItems(c: NavCounts | undefined, failedJobs: number,
  connectors: SettingsData["connectors"] | undefined, now: Date): { setup: SetupStep[] | null; items: TodayItem[] };
/** "hoje às 12:00", "amanhã às 09:00", or "dia 05/12 às 09:00", in São Paulo time. */
export function formatNextPost(iso: string, now: Date): string;
```

The item keys and links are:
- `review` → `/rascunhos`
- `failed` → `/rascunhos`
- `jobs` → `/rotinas`
- `next` → `/rascunhos`
- `test` → `/ajustes/publicacao`

Items are listed in that order, with these tones:
- `review` → `todo`
- `failed` → `fail`
- `jobs` → `fail`
- `next` → `quiet`
- `test` → `warn`

`test` appears only when setup is done (`setup === null`) and `publish_live` is false. Its text is
"Modo de teste: os posts aprovados só são simulados".

- [ ] **Step 1: Write the failing tests** (`describe("todayItems")` and `describe("formatNextPost")`)

```ts
const none = { drafts_pending: 0, drafts_failed: 0, products: 0, posts_today: 0, next_post_at: null };
const ready = { shopee: "configured", telegram: "configured", pinterest: "missing", publish_live: true } as const;
const now = new Date("2026-12-03T13:00:00Z"); // 10:00 in São Paulo

it("lists nothing when nothing waits and nothing is scheduled", () =>
  expect(todayItems(none, 0, ready, now)).toEqual({ setup: null, items: [] }));
it("lists drafts to review, failures and routines in that order", () =>
  expect(todayItems({ ...none, drafts_pending: 5, drafts_failed: 1 }, 2, ready, now).items.map((i) => [i.key, i.text, i.to])).toEqual([
    ["review", "5 rascunhos para revisar", "/rascunhos"],
    ["failed", "1 rascunho falhou ao publicar", "/rascunhos"],
    ["jobs", "2 rotinas falharam", "/rotinas"],
  ]));
it("shows the next post", () =>
  expect(todayItems({ ...none, next_post_at: "2026-12-03T15:00:00Z" }, 0, ready, now).items[0].text).toBe("Próximo post hoje às 12:00"));
it("warns about test mode once setup is done", () =>
  expect(todayItems(none, 0, { ...ready, publish_live: false }, now).items.map((i) => i.key)).toEqual(["test"]));
it("shows setup steps while Shopee or Telegram is missing, with no test-mode line", () =>
  expect(todayItems(none, 0, { ...ready, telegram: "missing", publish_live: false }, now)).toEqual({
    setup: [{ key: "shopee", done: true }, { key: "telegram", done: false }, { key: "live", done: false }], items: [],
  }));
it("shows no setup before the settings load", () => expect(todayItems(none, 0, undefined, now).setup).toBeNull());

it("says today, tomorrow, or the date", () => {
  expect(formatNextPost("2026-12-03T15:00:00Z", now)).toBe("hoje às 12:00");
  expect(formatNextPost("2026-12-04T12:00:00Z", now)).toBe("amanhã às 09:00");
  expect(formatNextPost("2026-12-05T12:00:00Z", now)).toBe("dia 05/12 às 09:00");
  expect(formatNextPost("2026-12-04T02:30:00Z", now)).toBe("hoje às 23:30"); // still the 3rd in São Paulo
});
```

- [ ] **Step 2: Run them and watch them fail**

Run: the frontend checks command.
Expected: FAIL. `./today` doesn't exist yet.

- [ ] **Step 3: Implement `today.ts`**

Compare calendar days in `America/Sao_Paulo` with `Intl.DateTimeFormat("pt-BR", { timeZone: "America/Sao_Paulo", ... })`,
which is how `formatDateSP` in `lib/format.ts` does it. Singular and plural follow the `count` helper in `lib/nav.ts`.

- [ ] **Step 4: Run the frontend checks**

Expected: tsc clean, all vitest tests pass, and oxlint shows only the 6 known warnings.

- [ ] **Step 5: Commit and push**

Message: "Resultados: the Hoje strip's logic"

---

### Task 5: The Resultados page

**Files:**
- Modify: `frontend/src/pages/Overview.tsx`

**Interfaces:**
- Consumes:
  - `todayItems` and `formatNextPost` (Task 4);
  - `useNavCounts`, `useJobs` and `useSettings` from `api/hooks.ts`;
  - the new `Overview` fields (Task 2).

- [ ] **Step 1: Build the "Hoje" strip**

Add a `TodayStrip` component above the commission section, inside a `Panel`:
- Each item is a `Link` to its `to`, toned like the nav badges: `todo` amber, `fail` red, `warn` the test-mode
  `text-warn`.
- When `setup` is non-null, render `SetupSteps`, one step per key:
  - "Salve as chaves da Shopee" → `/ajustes/integracoes`
  - "Conecte seu canal do Telegram" → `/ajustes/integracoes`
  - "Ligue Publicar de verdade" → `/ajustes/publicacao`
- When there is no setup and no items, render nothing.

The failed-jobs count works the same way as in `App.tsx`: `useJobs().data?.filter((j) => j.last_run?.status === "failed").length ?? 0`.

- [ ] **Step 2: Add the period figures**

- Next to the total, show the change when `Number(previous_total) > 0`: "+18% vs 30 dias antes" or "−7% vs …",
  rounded to a whole percent. Use `text-earned` for a rise and `text-muted` for a drop.
- Add two `Stat`s: "confirmado" and "a confirmar".
- Add a `Stat` for "posts" (`data.posts`), and one for "por post" (`formatBRL(total / posts)`), shown only when
  `posts > 0`.
- Keep the existing "pedidos" and "sem post identificado" stats.
- Drop "por pedido, em média". R$ per post replaces it as the per-unit figure.

- [ ] **Step 3: Clicks on "Posts que mais renderam"**

Give `Ranking` an optional `note?: string` on each row, shown before "N pedidos" in the same muted style. For top
posts, pass `note: r.clicks === undefined ? undefined : `${r.clicks} cliques``. Use "1 clique" for one click.

- [ ] **Step 4: Run the frontend checks**

Expected: tsc clean, vitest passes, and oxlint shows only the 6 known warnings.

- [ ] **Step 5: Check it in the browser**

Start the preview (`.claude/launch.json`) and sign in with the emulator test account. Open `/` and check each case:
1. **A new account:** the setup steps show, with Shopee unticked.
2. **With sample data on:** the period figures and the per-post value show.
3. **The 7/30/90 switch:** the comparison label follows the period.
4. **The console:** no errors.

Take a screenshot to show the result.

- [ ] **Step 6: Commit and push**

Message: "Resultados: Hoje strip, confirmed vs pending, posts and per-post value, link-page clicks"
