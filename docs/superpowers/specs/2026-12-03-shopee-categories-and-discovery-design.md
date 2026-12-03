# Shopee categories and better discovery — design

Date: 2026-12-03. Covers items 2 (better discovery) and 4 (use the fields we already get) of
[doc 17](../../17-shopee-open-api.md), plus replacing niches with Shopee's own categories.
Item 1 of doc 17 (score on the total commission) is done in 70d428a.

Each decision is marked **(yours)** when you made it in the conversation, or **(mine)** when I made it.

## Why

- Niches are free-text names plus keywords. People edit them, but the name means nothing to Shopee, and the keyword search
  is the only way products get in. Products whose titles miss the keywords are never found.
- Shopee already sorts every product into categories (`productCatIds` = [L1, L2, L3]) and can list products by category.
  Using its categories directly finds better products with less setup, and makes "which niche is this?" automatic.
- What a person should decide is only **which categories to post about** (yours). Everything else is the hub's job.

## Goals

1. Replace niches with **categories** taken from Shopee's own list, everywhere (approach B, yours).
2. A person picks categories from a list, optionally narrows each to some subcategories, and optionally adds keywords (yours).
3. Discovery finds products by category first; the keyword search stays as a second source (yours).
4. Better product quality: proven sellers, real ratings, seller-backed commission, and a score that aims at
   expected earnings per post ([doc 18](../../18-product-floors-and-scoring.md)).
5. Posts use the discount and a trust line ("Loja Oficial" / "Indicado") (doc 17 item 4).
6. One shared, weekly-refreshed category list for the whole service (yours).
7. Your account moves to the new system once; old niche data is deleted (yours).

## Non-goals

- Doc 17 items 3, 5, 6, 7 and 8 (re-check before posting, links, richer conversions, price history, bio sub-ID). They get
  their own designs later, in that order.
- Level-3 categories. L1 and L2 only.
- Renaming categories per account, or custom categories that aren't Shopee's.
- Scheduling that favours offers whose extra commission ends soon.
- Shopee Offer (flat 5%) and the XTRA shop lists as sources (doc 17, "Not worth building").

## Anti-goals (a failure even if it works)

- Junk products: items with no sales, no rating, or rated below 4.5. Never sort by commission alone (`sortType: 5`).
- Firestore writes that grow with discovery: still save only about 2× drafts per day per person.
- Losing your keywords, music choices, pinned or excluded products in the migration.
- Breaking existing posts: their links, the link-in-bio page, and conversions must keep working.
- Any person's keys or data showing to another person through the shared list.

## Constraints

- Shopee: 8000 calls/hour per app; the timestamp within 10 min of Shopee's clock. Errors 10000/10030 retried as today.
- Multi-user service ([memory: Firebase multi-user]). Per-person data stays under `users/{uid}/…`. The shared list is
  written only by the server.
- Test mode (`FixtureConnector`) must keep working end to end with the new sources, without keys.
- Firestore indexes: every query declared in code needs its entry in `firestore.indexes.json`
  (`test_every_declared_query_has_an_index`; currently fails for an unrelated path reason, see "Left to the builder").

## Approaches

- **A. Keep the niche record and add a Shopee category id to it.** Smallest change, but the editable name keeps
  meaning nothing and every screen still says "nicho". Rejected by you.
- **B. Replace niches with a new "category" record everywhere** (store, fields, API, screens). Bigger change, one clear
  concept. **Chosen by you ("Go with B").**
- **C. No per-person record: just a list of enabled category ids on the user document.** Smallest data, but it has no
  place for per-category keywords, subcategories and music, which you want. Ruled out.

## The design

### 1. The shared category list

- **Store:** top-level Firestore collection `shopee_categories`, one document per category, id = Shopee's category id
  (string). Outside every account; written only by the server (mine).
- **Fields:** `id`, `level` (1 or 2), `parent` (L1 id for an L2, else null), `name_en`, `name_pt`, `gone_since`
  (null while Shopee still has it), `updated_at` (mine).
- **Refresh job, weekly** (yours: "a job that updates shopee categories and subcategories"):
  - **L1:** `shopeeOfferV2` lists all 30, with ids (seen live on 2026-12-03; table below).
  - **L2:** reads both Product Feed FULL files ("Shopee Brasil" and "Shopee Oficial BR"; about 220 calls) and collects
    every `global_catid2` with its name and parent.
  - Translates **new** names to Portuguese once with the existing OpenRouter client; never re-translates a known one.
  - The feeds are samples (110k of all Shopee items), so an L2 can be real but missing from them (mine):
    - **L2 ids** also come from every `productCatIds[1]` the searches see; those without a feed name wait out of the
      picker until a name turns up.
    - **"Gone"** only after **3 weekly refreshes in a row** without the category in the feeds or the searches. Then
      `gone_since` is set and Ajustes shows "não existe mais na Shopee". It is never deleted, so posts and settings
      that point at it still read.
    - **L1s** come from `shopeeOfferV2` (below), which lists all of them, so they never depend on the sample.
  - It is **one service-level job**, not one per person (mine): it uses the keys of the first allowed person whose keys
    work. The feed is the same for everyone and only categories are kept, so nothing of that person's leaks. If nobody
    has working keys, it logs and keeps the old list.
  - **First run:** at deploy, before the migration, so the list exists when your account moves.
- **Seed for test mode:** the 30 L1 ids below plus a few L2s as a JSON fixture, loaded when the collection is empty
  and the connector is the fixture (mine).
- **The 30 L1 ids** (live `shopeeOfferV2`, 2026-12-03; English names as Shopee groups them):
  100001 Health, 100009 Fashion Accessories, 100010 Home Appliances, 100011 Men Clothes, 100012 Men Shoes,
  100013 Mobile & Gadgets, 100015 Travel & Luggage, 100016 Women Bags, 100017 Women Clothes, 100531 Food Delivery,
  100532 Women Shoes, 100533 Men Bags, 100534 Watches, 100535 Audio, 100629 Food & Beverages, 100630 Beauty,
  100631 Pets, 100632 Mom & Baby, 100633 Baby & Kids Fashion, 100634 Gaming & Consoles, 100635 Cameras & Drones,
  100636 Home & Living, 100637 Sports & Outdoors, 100638 Stationery, 100639 Toys & Hobbies, 100640 Automobiles,
  100641 Motorcycles, 100642 Tickets, 100643 Books, 100644 Computers & Accessories.
  The probe confirms the five defaults list real products before they're seeded.

### 2. A person's categories (replaces niches)

- **Store:** `users/{uid}/categories/{shopee_l1_id}`. The document id is Shopee's id, so a category can't be added twice (mine).
- **Fields:**
  - `enabled` (bool)
  - `subcategories`: list of L2 ids; **empty = the whole category** (yours: multi-select of subcategories)
  - `keywords`: list of strings, optional (yours)
  - `mood`: music style key or null (carried over from niches; null = the default for the category name, via
    `music.style_for(name_pt)`)
- The display name always comes from the shared list (`name_pt`); it isn't stored per person (mine).
- **New accounts** start with 5 categories on (yours: "the research's picks"): Casa e Decoração (100636), Beleza
  (100630), Pets (100631), Mãe e Bebê (100632), Esportes (100637). No keywords. `ensure_user` seeds these instead of
  `DEFAULT_NICHES`, which is deleted.
- **Limit:** none beyond the shared list: only L1 ids in it are accepted, once each. `MAX_NICHES` goes (mine).

### 3. Products, posts and conversions

- `Product.niche_id` → `Product.category_id` (Shopee L1 id) and new `Product.subcategory_id` (L2 id, optional).
  The `products` index on `niche_id` becomes `category_id` (both sort orders it has today).
- New product fields, all from `productOfferV2` (doc 17 item 4): `discount_rate` (`priceDiscountRate`), `shop_type`
  (`shopType` list), `period_end` (`periodEndTime`, null for the year-3000 placeholder), `shop_id`,
  `shopee_commission_rate`, `price_max`, `category_ids` (the raw [L1, L2, L3]).
- `Post.niche` → `Post.category` and `Conversion.niche` → `Conversion.category`: the Portuguese name at posting time,
  a snapshot string as today.

### 4. Discovery (`jobs/ingest.py`)

For each enabled category, the hub gathers candidates from these sources, then scores and saves exactly as today
(only about 2× drafts per day are written):

1. **By category** (primary, yours: "Category is enough"): `productOfferV2` filtered by the category, sorted by most
   sold (`sortType: 2`), 2–3 pages. When subcategories are chosen, one query per subcategory instead of the L1.
   Which form works (`productCatId` filter with `sortType`, or `listType: 3/4` with `matchId`) is settled by a probe
   first; see "Left to the builder".
2. **Seller-backed by category:** the same with `isAMSOffer: true`, if the filter form allows it (mine).
3. **Top Performing** (`listType: 2`, 2–3 pages, once per run for all categories): each product joins the enabled
   category matching its `productCatIds[0]`, and must also match a chosen subcategory (`productCatIds[1]`) when the
   category has any. Others are dropped.
4. **Keywords** (secondary, yours): each keyword as today (relevance), plus `keyword + isAMSOffer: true +
   sortType: 2`. Results stay in the category the keyword was typed under, whatever Shopee's category says, and are
   **not** narrowed by its chosen subcategories: a keyword is the person's own explicit pick (mine, matching how niches
   work today). Their `subcategory_id` is their own `productCatIds[1]`.

- **If the probe finds no category filter that takes `sortType`/`isAMSOffer`** (doc 17: "a `listType` query takes no
  other filter"): source 1 uses `listType` 3/4 in Shopee's own order, source 2 is dropped, and the floors and the score
  do the sorting, since every candidate is scored anyway (mine).

- **Floors, for every source:** a rating present (not "0"), rating ≥ 4.5, sales ≥ 50 (backed by
  [doc 18](../../18-product-floors-and-scoring.md); confirmed by you after that research).
  Never `sortType: 5` alone. Floors apply to new candidates only: pinned products are refreshed as today whatever
  their numbers, and stored products are left as they are (mine).
- **When a product shows up in several sources,** the first category it was found under wins (as today).
- **Score:** replaced by the one proposed in [doc 18](../../18-product-floors-and-scoring.md) (yours: "Yes, add it").
  It aims at expected earnings per post. All terms 0–1, total ≤ 1, so `PINNED_BOOST` still puts pinned first:

  | Term | Weight | Formula |
  |---|---|---|
  | Trust | 0.25 | R_adj = (sales·R + 100·4.5) / (sales + 100), mapped from 4.0–4.8 to 0–1 (clamped) |
  | Demand | 0.30 | min(log10(sales + 1) / 5, 1), as today |
  | Earnings | 0.25 | min(ln(1 + commission R$) / ln(21), 1), commission R$ = price × `commissionRate` |
  | Price band | 0.10 | as today (R$ 20–80 = 1, up to R$ 150 = 0.5, else 0) |
  | Discount | 0.05 | min(`priceDiscountRate` / 60, 1) |
  | Loja Oficial | 0.05 | 1 if `shopType` contains 1, else 0 |

  - `MIN_SCORE` 0.3 is unchanged. Stored products are re-scored when the next search sees them, as today.
  - Products saved before this change have no discount or shop type until then; those terms count as 0 (mine).
  - A test pins doc 18's live check: a 5.0 with 3 sales ranks below a 4.6 with 5,000 sales, and R$ 2.46 a sale
    ranks below R$ 10 a sale at the same rating and sales.
- **Call budget:** about 5 categories × (3 + 3) pages + 3 Top Performing pages + keywords × 6 pages: under 100
  calls a day per person, far inside 8000/hour.
- One failing source or keyword doesn't stop the rest (as today); the run reports which failed.

### 5. Drafts, copy, music, link page

- **Drafting rotation** (`jobs/drafting.py`): enabled categories take turns, exactly as niches do today
  (`MIN_SCORE` 0.3 unchanged).
- **Brief and copywriter:** "Categoria: <name_pt>" replaces "Nicho: …"; the copywriter gets the category's keywords
  as today's niche keywords. New facts in the brief: the discount ("-68%") when `discount_rate` > 0, and the trust
  line "Loja Oficial" (`shopType` 1) or "Indicado" (2 or 4). Templates without the AI use them too (doc 17 item 4).
- **Music:** `soundtrack.niche_style` → `category_style`: the category's `mood`, else `music.style_for(name_pt)`.
- **Link-in-bio page:** the filter buttons and `data-niche` become categories (`data-category`), by name.
- **Produtos page:** shows "comissão extra até DD/MM" when `period_end` is set (mine; for the person only, never in
  posts), the discount, and the shop type.

### 6. API and screens

- `GET /settings` returns `categories` (each joined with its shared name, subcategory names and `gone`) instead of `niches`.
- `GET /categories`: the shared list, L1 with their L2 children, for the pickers (mine).
- `PUT /settings/categories` replaces `PUT /settings/niches`. It accepts only ids in the shared list, and subcategories
  that belong to their L1.
- `GET /products?category_id=` replaces `niche_id`.
- **Ajustes → "Categorias"** (replaces the niches editor; yours: "the add button would work like today for niches, but
  … select from the category list"):

```
Categorias                                   [+ Adicionar categoria ▾]
┌──────────────────────────────────────────────────────────────────┐
│ [on]  Casa e Decoração                                  Remover  │
│       Subcategorias: [Todas ▾]  (multi-select; empty = todas)    │
│       Palavras-chave: [organizador ×] [+]          (opcional)   │
│       Música: [Padrão da categoria ▾]                            │
├──────────────────────────────────────────────────────────────────┤
│ [off] Pets                                              Remover  │
│       …                                                          │
└──────────────────────────────────────────────────────────────────┘
```

  "Adicionar categoria" lists only L1s not yet added. A category with `gone_since` shows "não existe mais na Shopee".
- **Produtos:** the niche filter becomes a category filter.
- Every user-facing "nicho" becomes "categoria".

### 7. One-time migration (yours: "migrate … once and delete old data")

A script run once on the server against every account; safe to run twice (mine):

1. **Map each niche to an L1**, in this order:
   - the 16 `DEFAULT_NICHES` names by a fixed table in the script (below);
   - else by name against the shared list's `name_pt` (accents and case ignored);
   - else the L1 most of its first-page keyword results fall into (`productCatIds[0]`), using that account's keys;
   - else (no keys, no results, or a tie) the niche is **skipped and reported**; its products keep `niche_id`, and the
     niches collection is not deleted for that account until it's mapped (mine).
2. Default-niche table (from the live `shopeeOfferV2` ids):

   | Old niche | L1 id |
   |---|---|
   | Acessórios de Moda | 100009 |
   | Eletrodomésticos | 100010 |
   | Celulares e Dispositivos | 100013 |
   | Viagens e Bagagens | 100015 |
   | Relógios | 100534 |
   | Animais Domésticos | 100631 |
   | Jogos e Consoles | 100634 |
   | Câmeras e Drones | 100635 |
   | Casa e Decoração | 100636 |
   | Esportes e Atividades ao Ar Livre | 100637 |
   | Papelaria | 100638 |
   | Hobbies e Coleções | 100639 |
   | Computadores e Acessórios | 100644 |
   | Peças e Acessórios para Veículos | 100640 |
   | Saúde | 100001 |
   | Beleza | 100630 |
3. **Several niches on one category:** keywords merged without duplicates, on if any was on, the first mood kept.
4. **Enabled flags carry over** (mine): your account keeps the choices you made, not the 5 new-account defaults.
5. **Products:** `niche_id` → the mapped `category_id`. Pinned and excluded flags stay. The next search fills the new fields.
6. **Posts and conversions:** `niche` → `category`, renamed to the matched category's Portuguese name.
7. **Link-in-bio:** its stored card list has a `niche` key per card; the script renames it to `category` the same way
   and rebuilds the page.
8. **Delete** `users/{uid}/niches`, after writing them to a JSON backup on the server. Print a per-account summary
   (niche → category, counts), no secrets.

**How it runs (mine):** `--dry-run` first prints the summary and changes nothing. It runs inside the app container
(`docker exec … python -m scripts.<name>`), which already has the Firestore credentials, right after the deploy that
ships the new code. Until it runs, your account has no categories, so searches find nothing; the scheduled jobs run at
3:00–7:00, so deploying and migrating in the same sitting avoids any gap. No dual-read code (only your test account
exists, yours).

## Left to the builder

- **Probe first (before coding discovery):** with your saved keys, as before (read-only):
  - does `productCatId` combine with `sortType: 2` and `isAMSOffer`, without a keyword? Else use `listType: 3` or `4`
    with `matchId`, and record which one lists a category;
  - do the feed's `global_catid1/2` equal `productCatIds[0]/[1]`? If not, the list's ids come from `productOfferV2`
    and the feed only gives names;
  - are the feed's category names English or Portuguese? Skip the translation if Portuguese;
  - is `sales` lifetime or recent, and does it count cancelled orders? Compare a few with the product pages
    (doc 18, "Unknown");
  - how many Top Performing products per page fit the 5 default categories (doc 17 "Still open").
  Write the answers into doc 17.
- The exact connector method shape for the new sources (one `fetch_offers` with options, or one method per source).
- The `firestore.indexes.json` path failure in `test_every_declared_query_has_an_index`: fix the test's path so the new
  `category_id` index is actually checked.
- Where the service-level weekly job lives in `scheduler.py` (beside the per-person jobs, shown on the Jobs page or not).
- Test mode: fixture offers carry `category_ids`, `shop_type` and `discount_rate`, so every path runs without keys.
- Frontend types, hooks (`useSaveCategories`), and the vitest/oxlint/tsc checks.
