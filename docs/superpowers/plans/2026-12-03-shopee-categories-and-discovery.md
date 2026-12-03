# Shopee Categories and Discovery Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace niches with Shopee's own categories, find products by category with quality floors, score them by expected earnings per post, and move the one existing account over once.

**Architecture:** A server-only `shopee_categories` collection holds Shopee's category tree, refreshed weekly by one service-level job. Each person keeps `users/{uid}/categories/{l1_id}` (on/off, subcategories, keywords, music). Ingest gathers candidates per category from several `productOfferV2` sources, drops those below the floors, scores them, and saves the best as today.

**Tech Stack:** FastAPI + Firestore (emulator in tests), APScheduler, httpx; React + Vite + TanStack Query + Tailwind.

**Spec:** `docs/superpowers/specs/2026-12-03-shopee-categories-and-discovery-design.md` (score: `docs/18-product-floors-and-scoring.md`)

## Global Constraints

- Work on `main`; commit and push each task (AGENTS.md). Commit messages end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Never commit secrets.
- Backend tests: `docker compose -f docker-compose.dev.yml exec -T backend sh -c "uv run pytest -q -p no:cacheprovider tests/<file>"`. The full suite takes ~3.5 min: run it in the background.
- Frontend checks: `docker compose -f docker-compose.dev.yml run --rm --no-deps frontend sh -c "npx tsc -b && npx vitest run && npx oxlint"`.
- Files are written with LF line endings.
- Floors: a rating present (not 0), rating ≥ 4.5, sales ≥ 50. New candidates only; pinned products refresh whatever their numbers. Never `sortType: 5` alone.
- Score terms are 0–1 and the total ≤ 1 (`PINNED_BOOST` = 10 stays). `MIN_SCORE` 0.3 unchanged.
- New-account defaults, all on: 100636 Casa e Decoração, 100630 Beleza, 100631 Pets, 100632 Mãe e Bebê, 100637 Esportes.
- Every user-facing "nicho" becomes "categoria". A gone category shows "não existe mais na Shopee".
- Shopee: 8000 calls/hour per app. Saved products per run stay at about 2 × drafts per day.
- Never print anyone's keys. The probe (Task 4) reads the saved Shopee keys read-only, as before.

## Review Focus

1. A product whose category the person later removes: drafting, the Produtos filter and the link page must still work (it just isn't drafted). Test in Task 3.
2. An offer with `ratingStar` "0" or missing `productCatIds`: dropped by the floors or kept under the keyword's category, never a crash. Test in Task 5.
3. `PUT /settings/categories` with an unknown id, a duplicate id, or an L2 under the wrong L1: 422, nothing saved. Test in Task 7.
4. The weekly refresh when no person has working keys, or Shopee fails midway: the old list stays as it was, and nothing is marked missed. Test in Task 4.
5. Migration run twice, or on an account with no niches: the second run changes nothing. Test in Task 9.

---

### Task 1: Read the extra offer fields

**Files:**
- Modify: `backend/app/connectors/base.py` (Offer), `backend/app/connectors/shopee.py:93-115`, `backend/app/connectors/fixture.py`, `backend/app/store/records.py` (Product)
- Test: `backend/tests/test_shopee_connector.py`, `backend/tests/test_fixture_connector.py`

**Interfaces:**
- Produces: `Offer` gains, all with defaults so other constructors keep working:
  - `discount_rate: int = 0`
  - `shop_type: tuple[int, ...] = ()`
  - `period_end: datetime | None = None`
  - `category_ids: tuple[int, ...] = ()`
  - `shop_id: str = ""`
  - `shopee_commission_rate: Decimal = Decimal(0)`
  - `price_max: Decimal | None = None`
- Produces: `Product` gains:
  - `discount_rate: int = 0`
  - `shop_type: list[int]`
  - `period_end: datetime | None = None`
  - `category_ids: list[int]`
  - `shop_id: str | None = None`
  - `shopee_commission_rate: Decimal = Decimal(0)`
  - `price_max: Decimal | None = None`
- Produces: `NO_END = 32503651199` in `connectors/shopee.py`. That `periodEndTime` becomes `None`.

- [ ] **Step 1: Write the failing tests.** Add `test_offers_carry_discount_shop_type_period_and_categories` to `test_shopee_connector.py`. Its node has `priceDiscountRate: 68`, `shopType: [1]`, `periodEndTime: 1798772399`, `productCatIds: [100636, 100717, 0]`, `shopId: 123`, `shopeeCommissionRate: "0.03"` and `priceMax: "59.90"`. Assert:
  - `discount_rate == 68` and `shop_type == (1,)`
  - `period_end == datetime.fromtimestamp(1798772399, UTC)`
  - `category_ids == (100636, 100717, 0)` and `shop_id == "123"`
  - `shopee_commission_rate == Decimal("0.03")` and `price_max == Decimal("59.90")`

  Add `test_year_3000_means_no_end`: `periodEndTime: 32503651199` gives `period_end is None`.

  Add `test_fixture_offers_have_categories_and_shop_type` in `test_fixture_connector.py`. Every fixture offer has `len(category_ids) == 3` with `category_ids[0]` in the five default ids, `shop_type` in `{(), (1,), (2,)}`, and `0 <= discount_rate <= 80`.
- [ ] **Step 2: Run them.** Expected: FAIL (unexpected keyword / attribute error).
- [ ] **Step 3: Implement.** The query asks for `priceDiscountRate shopType periodEndTime productCatIds shopId shopeeCommissionRate priceMax`. The fixture draws these from its existing `rng`, after the current draws, so existing fixture values don't change. `ingest._merge` copies the new fields onto the product.
- [ ] **Step 4: Run** `tests/test_shopee_connector.py tests/test_fixture_connector.py tests/test_ingest.py`. Expected: PASS.
- [ ] **Step 5: Commit** "Read discount, shop type, offer period and categories from Shopee".

### Task 2: Score by expected earnings per post

**Files:**
- Modify: `backend/app/services/scoring.py`, `backend/app/jobs/ingest.py` (`offer_score`, `product_score`)
- Test: `backend/tests/test_scoring.py`

**Interfaces:**
- Produces: `score(price: Decimal, rating: float, sales: int, commission_rate: Decimal, discount_rate: int = 0, official: bool = False) -> float`, using doc 18's table exactly:
  - trust: `R_adj = (sales·R + 100·4.5)/(sales+100)`, then `clamp((R_adj−4.0)/0.8, 0, 1)`, weight 0.25
  - demand: `min(log10(sales+1)/5, 1)`, weight 0.30
  - earnings: `min(ln(1 + price·rate)/ln(21), 1)`, weight 0.25
  - price band: as today, weight 0.10
  - discount: `min(discount/60, 1)`, weight 0.05
  - official: weight 0.05
- `official` is `1 in shop_type`.

- [ ] **Step 1: Write the failing tests** (replace the two old tests whose expectations change):
  - `test_a_thin_five_star_ranks_below_a_proven_four_six`:
    `score(D("39.90"), 5.0, 3, D("0.20")) < score(D("39.90"), 4.6, 5000, D("0.20"))`.
  - `test_more_reais_per_sale_ranks_higher`:
    `score(D("18.89"), 4.9, 1495, D("0.13")) < score(D("39.90"), 4.9, 1495, D("0.26"))`.
  - `test_rates_above_fifteen_percent_still_count`:
    `score(D("40"), 4.8, 1000, D("0.15")) < score(D("40"), 4.8, 1000, D("0.58"))`.
  - `test_score_never_exceeds_one`:
    `score(D("50"), 5.0, 10**7, D("0.9"), 80, True) <= 1.0`.
  - `test_discount_and_official_shop_add_a_little`: each adds more than 0 and at most 0.05.
  - `test_doc18_live_ranking`: the 15 Top Performing rows from doc 18 sort with Creatina first and Panelas 7th. Rows go in a list in the test.
- [ ] **Step 2: Run** `tests/test_scoring.py`. Expected: FAIL.
- [ ] **Step 3: Implement** the formula. `offer_score` and `product_score` pass `discount_rate` and `official`.
- [ ] **Step 4: Run** `tests/test_scoring.py tests/test_ingest.py tests/test_drafts.py`. Expected: PASS. Fix only the expectations of tests that pinned old score values, and note each one in the commit message.
- [ ] **Step 5: Commit** "Score products by expected earnings per post (doc 18)".

### Task 3: Replace niches with categories in the backend

**Files:**
- Create: `backend/app/store/categories.py`, `backend/app/data/shopee_categories_seed.json`
- Modify:
  - Store: `backend/app/store/records.py`, `backend/app/store/catalog.py`, `backend/app/store/users.py`, `backend/app/store/__init__.py`
  - Jobs: `backend/app/jobs/ingest.py`, `backend/app/jobs/drafting.py`, `backend/app/jobs/conversions.py`
  - LLM: `backend/app/llm/brief.py`
  - Services: `backend/app/services/copywriter.py`, `backend/app/services/links.py`, `backend/app/services/bio.py`, `backend/app/services/soundtrack.py`
  - API: `backend/app/api/media.py`, `backend/app/api/products.py`
  - Scripts: `backend/scripts/eval_llm.py`
  - Repo root: `firestore.indexes.json`, `docker-compose.dev.yml`
- Test: `backend/tests/test_store_categories.py` (new). Update every test listed by `grep -rl niche backend/tests`.

**Interfaces:**
- Produces in `records.py`:
  - `ShopeeCategory(id: str, level: int, parent: str | None, name_en: str, name_pt: str, gone_since: datetime | None = None, misses: int = 0, updated_at: datetime)`
  - `Category(id: str, enabled: bool = True, subcategories: list[str] = [], keywords: list[str] = [], mood: str | None = None)`
  - `Product.niche_id` → `category_id: str | None` and `subcategory_id: str | None`
  - `Post.niche` → `category: str = ""`
  - `Conversion.niche` → `category: str | None`
  - `Niche` is deleted.
- Produces in `store/categories.py`:
  - `shared(client) -> dict[str, ShopeeCategory]` (all, gone included)
  - `save_shared(client, cats: list[ShopeeCategory]) -> None`
  - `seed_shared_if_empty(client) -> None` (loads the JSON seed: the 30 L1s from the spec plus 2 L2s under each default)
  - `of(db, enabled_only=False) -> list[Category]` (sorted by shared `name_pt`)
  - `get(db, cat_id) -> Category | None`
  - `save(db, wanted: list[Category]) -> None` (replace all, as `save_niches` did)
  - `name(client, cat_id) -> str` (the shared `name_pt`, or `""`)
  - `DEFAULTS = ("100636", "100630", "100631", "100632", "100637")`
- Produces in `catalog.py`: `list_products(db, category_id=None, ...)` and `best_unposted(db, category_id, ...)`. The index changes from `niche_id` to `category_id` with the same four sorts.
- Produces in `soundtrack.py`: `category_style(db, draft) -> str`, replacing `niche_style`.

- [ ] **Step 1: Write the failing tests** in `test_store_categories.py`:
  - `test_new_people_start_with_the_five_default_categories_on`. After `ensure_user`, `[c.id for c in categories.of(db)]` has the `DEFAULTS` set, all enabled, with no keywords.
  - `test_save_replaces_the_list`.
  - `test_shared_list_is_outside_every_account`. `save_shared` writes `shopee_categories/<id>` at the top level, not under `users/`.
  - `test_seed_loads_thirty_top_level_categories_once`.
  - `test_a_removed_category_doesnt_break_drafting_or_products` (Review Focus 1). A product with `category_id="100631"`, not in the person's categories: `list_products(db)` still returns it, `build_drafts` doesn't draft it, and nothing raises.
- [ ] **Step 2: Run** `tests/test_store_categories.py`. Expected: FAIL (module missing).
- [ ] **Step 3: Implement the store, then rename every caller.**
  - `grep -rn niche backend/app backend/scripts` must end empty, except `music.style_for`'s parameter name.
  - Drafting rotates over `categories.of(db, enabled_only=True)`.
  - The brief says `Categoria: <name_pt>`.
  - Copywriter and links use `categories.name(db.client, product.category_id)` and `categories.get(...).keywords`.
  - Bio cards use the `category` key and `data-category`.
  - `ensure_user` seeds `DEFAULTS` (doc id = category id). `DEFAULT_NICHES` is deleted.
  - Startup (`main.create_app`) calls `seed_shared_if_empty` only when the connector is the fixture, so test mode has a list.
- [ ] **Step 4: Update the indexes.**
  - Run `docker compose -f docker-compose.dev.yml exec -T backend uv run python -m scripts.write_indexes`.
  - Add `- ./firestore.indexes.json:/firestore.indexes.json` to the backend volumes in `docker-compose.dev.yml`, so `test_every_declared_query_has_an_index` and `write_indexes` find the file. Recreate the backend container.
- [ ] **Step 5: Update the old tests** that build `Niche`/`niche_id`, to `Category`/`category_id`. Keep what each one asserts.
- [ ] **Step 6: Run the full suite** in the background. Expected: all pass, `test_every_declared_query_has_an_index` included.
- [ ] **Step 7: Commit** "Replace niches with Shopee categories in the backend".

### Task 4: Probe, then the weekly category refresh

**Files:**
- Modify: `backend/app/connectors/base.py` (Protocol), `backend/app/connectors/shopee.py`, `backend/app/connectors/fixture.py`, `backend/app/scheduler.py`, `docs/17-shopee-open-api.md` ("Still open" answers)
- Create: `backend/app/services/categories.py`
- Test: `backend/tests/test_category_refresh.py`

**Interfaces:**
- Produces on connectors:
  - `fetch_top_categories() -> list[tuple[str, str]]`: (id, English name). From `shopeeOfferV2` `offerType 2`, paged; names stripped of the leading `"- - "`.
  - `fetch_feed_categories() -> list[tuple[str, str, str, str]]`: (l1_id, l1_name, l2_id, l2_name). From `listItemFeeds` FULL feeds and `getItemFeedData(datafeedId, offset, limit: 500)`, using `columns` JSON `global_catid1/2` and `global_category1/2`.
- Produces in `services/categories.py`:
  - `refresh(client, connector, llm, now) -> str` (a summary message)
  - `MISSES_TO_GONE = 3`
  - `seen_subcategories(client, pairs: set[tuple[str, str]], now)` (L1/L2 ids seen in searches, called by Task 5)
- Produces in `scheduler.py`: a service-level job `refresh_categories`, cron `0 5 * * 1`, registered once in `build_scheduler`. It uses the connector of the first person in `people()` whose `get_connector` is a `ShopeeConnector`.

- [ ] **Step 1: Probe (read-only, the person's saved keys, as in the earlier probes; never print keys).** Answer these and write them into doc 17 "Still open":
  - Does `productOfferV2(productCatId:X, sortType:2, isAMSOffer:true, limit:50)` work without a keyword? If not, does `listType:3` or `listType:4` with `matchId:X` list a category?
  - Do the feed's `global_catid1/2` equal `productCatIds[0]/[1]`?
  - Are the feed's names English or Portuguese?
  - Is `sales` lifetime or recent? Compare 3 items with their product pages.
  - How many Top Performing items per page fall in the 5 default categories?
- [ ] **Step 2: Write the failing tests:**
  - `test_refresh_adds_new_categories_and_translates_once`. The second run makes no LLM call for known names.
  - `test_a_category_is_gone_only_after_three_missed_refreshes`. `gone_since` is set on the 3rd miss. A category that returns has `misses` reset and `gone_since` cleared.
  - `test_refresh_keeps_the_list_when_shopee_fails` (Review Focus 4). The connector raises midway: the shared docs are unchanged and `misses` aren't incremented.
  - `test_refresh_without_working_keys_logs_and_keeps_the_list`.
  - `test_subcategories_seen_in_searches_join_the_list_without_a_name_until_one_turns_up`. They are stored with `name_pt=""`, and `/categories` (Task 7) hides them.
- [ ] **Step 3: Run** `tests/test_category_refresh.py`. Expected: FAIL.
- [ ] **Step 4: Implement.**
  - If Step 1 found Portuguese names, skip translation.
  - Translation is one OpenRouter call per refresh with all new names (a JSON map). If no LLM is configured, `name_pt = name_en`.
- [ ] **Step 5: Run** `tests/test_category_refresh.py tests/test_scheduler.py tests/test_shopee_connector.py`. Expected: PASS.
- [ ] **Step 6: Commit** "Refresh Shopee's category list weekly" (doc 17 included).

### Task 5: Find products by category

**Files:**
- Modify: `backend/app/connectors/base.py`, `backend/app/connectors/shopee.py`, `backend/app/connectors/fixture.py`, `backend/app/jobs/ingest.py`
- Test: `backend/tests/test_ingest.py`

**Interfaces:**
- Consumes: Task 4's probe answer, `categories.of`, `categories.seen_subcategories`.
- Produces: `fetch_offers(page: int, *, keyword: str | None = None, category_id: str | None = None, ams_only: bool = False, top: bool = False) -> tuple[list[Offer], bool]`. Its keyword-only call keeps today's behaviour. With `category_id` it uses the form the probe found (sort by sales and `ams_only` only if that form allows it).
- Produces in `ingest.py`:
  - `FLOOR_RATING = 4.5`
  - `FLOOR_SALES = 50`
  - `passes_floors(o: Offer) -> bool`
  - candidates map `external_id → (Offer, category_id)`

- [ ] **Step 1: Write the failing tests:**
  - `test_category_products_join_their_category_without_a_keyword`
  - `test_chosen_subcategories_narrow_category_and_top_performing_results`
  - `test_top_performing_keeps_only_enabled_categories`
  - `test_keyword_results_stay_in_their_category_and_ignore_subcategories`
  - `test_floors_drop_unrated_low_rated_and_little_sold_offers`, with `ratingStar` "0", 4.4, and sales 49 (Review Focus 2)
  - `test_an_offer_without_category_ids_is_kept_only_from_a_keyword` (Review Focus 2)
  - `test_pinned_products_refresh_even_below_the_floors`
  - `test_one_failing_source_keeps_the_rest_and_reports`
  - `test_saved_products_stay_at_twice_drafts_per_day`
- [ ] **Step 2: Run** `tests/test_ingest.py`. Expected: the new tests FAIL.
- [ ] **Step 3: Implement.**
  - Sources, in this order:
    1. by category (one query per chosen subcategory, else the L1), 3 pages;
    2. seller-backed by category, if the probe allows;
    3. Top Performing, 3 pages, once per run;
    4. per keyword: relevance, plus `ams_only`, 3 pages each.
  - The first category a product is found under wins.
  - `subcategory_id = str(category_ids[1])` when present.
  - Floors apply before scoring.
  - Seen L1/L2 pairs go to `seen_subcategories`.
- [ ] **Step 4: Run** `tests/test_ingest.py tests/test_fixture_connector.py tests/test_demo.py`. Expected: PASS.
- [ ] **Step 5: Commit** "Find products by Shopee category with quality floors".

### Task 6: Discount and trust line in posts; offer details on Produtos

**Files:**
- Modify: `backend/app/llm/brief.py` (`Facts`, `facts_text`), `backend/app/services/copywriter.py` (`facts_for`, `template_content`), `backend/app/api/products.py` (`product_dict`)
- Test: `backend/tests/test_copywriter.py`, `backend/tests/test_llm_core.py`, `backend/tests/test_api.py`

**Interfaces:**
- Produces: `Facts` gains `discount_rate: int = 0` and `trust: str = ""` (`"Loja Oficial"` if 1 in `shop_type`; `"Indicado"` if 2 or 4; else `""`).
- Produces: `product_dict` gains `discount_rate`, `shop_type`, `period_end`, `category_id`, `subcategory_id`.

- [ ] **Step 1: Write the failing tests:**
  - `test_facts_mention_the_discount_and_official_shop`. `facts_text` contains the lines `"Desconto: 68%"` and `"Selo da loja: Loja Oficial"`. Neither line appears when the discount is 0 and the trust value is `""`.
  - `test_template_hook_uses_the_discount`. With `discount_rate=40`, the template hook contains `"40% OFF"`. With `discount_rate=0`, the hook is today's.
  - `test_products_api_returns_offer_details`.
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement.** The prompt's existing rule "never write the value" covers prices only, so the discount percent may be written.
- [ ] **Step 4: Run** `tests/test_copywriter.py tests/test_llm_core.py tests/test_api.py`. Expected: PASS.
- [ ] **Step 5: Commit** "Use the discount and the shop's trust line in posts".

### Task 7: Categories API

**Files:**
- Modify: `backend/app/api/settings.py`, `backend/app/api/products.py`, `backend/app/main.py` (router), or a new `backend/app/api/categories.py`
- Test: `backend/tests/test_api.py`

**Interfaces:**
- Produces:
  - `GET /categories`: `[{id, name, gone, children: [{id, name}]}]`. Named only, sorted by name. Gone L1s are listed with `gone: true`.
  - `GET /settings` returns `categories: [{id, name, gone, enabled, subcategories: [{id, name}], keywords, mood}]`. `mood` defaults to `music.style_for(name)`. The response has no `niches`.
  - `PUT /settings/categories` takes body `[{id, enabled, subcategories: [str], keywords: [str], mood: str | null}]` and returns the same shape as `GET /settings` `categories`.
  - `GET /products?category_id=`.

- [ ] **Step 1: Write the failing tests:**
  - `test_put_categories_rejects_unknown_duplicate_and_misplaced_ids` (Review Focus 3). Each case gives 422 and leaves the stored list unchanged.
  - `test_put_then_get_categories_round_trips`
  - `test_categories_list_hides_unnamed_subcategories_and_marks_gone`
  - `test_products_filter_by_category`
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement.** Remove `PUT /settings/niches`, `NicheIn`, `niche_dict` and `MAX_NICHES`.
- [ ] **Step 4: Run** `tests/test_api.py tests/test_hardening.py`. Expected: PASS.
- [ ] **Step 5: Commit** "Categories API replaces the niches API".

### Task 8: Ajustes → Categorias and the Produtos filter

**Files:**
- Modify: `frontend/src/api/client.ts`, `frontend/src/api/hooks.ts`, `frontend/src/pages/Settings.tsx`, `frontend/src/pages/Products.tsx`, `frontend/src/pages/AccountSettings.tsx`, `frontend/src/pages/Jobs.tsx`
- Test: `frontend/src/pages/Settings.test.tsx` (new, vitest + Testing Library, as the existing tests do)

**Interfaces:**
- Consumes: Task 7's shapes.
- Produces:
  - `Category` and `ShopeeCategory` types
  - `useCategories()` (`GET /categories`)
  - `useSaveCategories()`
  - `DEFAULT_PRODUCT_PARAMS.categoryId`
  - `CategoriesEditor`, replacing `NichesEditor`; the section id is `categorias`

- [ ] **Step 1: Write the failing tests:**
  - `adds only categories not yet chosen`
  - `saves subcategories, keywords, music and on/off`
  - `shows "não existe mais na Shopee" for a gone category`
- [ ] **Step 2: Run the frontend checks.** Expected: FAIL.
- [ ] **Step 3: Implement.**
  - Follow the spec's sketch.
  - "Adicionar categoria" is a `Select` of the remaining L1s.
  - Subcategories are a multi-select of checkboxes in a popover or disclosure. Empty means "Todas".
  - Keywords stay comma-separated.
  - Music keeps today's `Select` ("Padrão da categoria" when unset).
  - Each row has "Remover".
  - Products:
    - a category `Select`;
    - each product shows its discount and "Loja Oficial"/"Indicado";
    - when `period_end` is set, it shows "comissão extra até DD/MM".
  - The Jobs page gets a label for `refresh_categories`.
  - `grep -rni "nicho\|niche" frontend/src` ends empty.
- [ ] **Step 4: Run the frontend checks.** Expected: tsc clean, all vitest pass, oxlint shows no new warnings (6 old ones remain).
- [ ] **Step 5: Check it in the browser.** Use the dev preview and the emulator test account: add, narrow, save and reload Categorias, and filter Produtos. Take a screenshot.
- [ ] **Step 6: Commit** "Ajustes: choose Shopee categories instead of niches".

### Task 9: One-time migration script

**Files:**
- Create: `backend/scripts/migrate_niches.py`
- Test: `backend/tests/test_migrate_niches.py`

**Interfaces:**
- Produces: `migrate(client, uid, connector_for: Callable[[str], Connector | None], dry_run: bool) -> dict`, which returns the per-account summary. It also provides `main()` with `--dry-run`. The script reads raw `users/{uid}/niches` docs; the `Niche` record no longer exists.
- `DEFAULT_MAP`: the 16-row table from the spec, by old name.

- [ ] **Step 1: Write the failing tests:**
  - `test_default_niches_map_by_the_fixed_table`
  - `test_two_niches_on_one_category_merge_keywords_and_keep_on`
  - `test_an_unknown_niche_goes_to_its_keyword_results_majority`
  - `test_an_unmappable_niche_is_skipped_and_niches_are_kept`
  - `test_products_posts_conversions_and_bio_cards_are_renamed`
  - `test_dry_run_changes_nothing`
  - `test_running_twice_changes_nothing_more` (Review Focus 5)
  - `test_niches_are_backed_up_before_delete`: the JSON is written to `data_dir/migrations/niches-<uid>.json`
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement**, following spec section 7 in order. Enabled flags carry over.
- [ ] **Step 4: Run** `tests/test_migrate_niches.py`, then the full suite in the background. Expected: PASS (all).
- [ ] **Step 5: Commit** "Script to move niches to categories once".

### After the last task (not a code task)

These need the user's go-ahead: deploy only when asked.
1. Deploy with `gh workflow run deploy.yml --ref main`.
2. Deploy the Firestore indexes: `firebase deploy --only firestore:indexes --project fid-affiliate-hub` (needs the user's Firebase login).
3. In the container, run `refresh_categories` once. Then run `python -m scripts.migrate_niches --dry-run`, show the user the summary, and after their OK run it for real.
