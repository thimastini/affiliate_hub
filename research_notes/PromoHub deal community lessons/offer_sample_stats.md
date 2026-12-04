# PromoHub: statistics from 4,000 sampled offers (primary source)

Checked 2026-12-03, read-only, through the same `/api/offers` query the site's front end makes
(`page=N&perPage=100&sortBy=createdAt&filter=status::ne::false`). Sample: every 23rd page from 1 to 917 (40 pages
x 100 offers = 4,000), plus pages 2, 3, 4, 6, 10, 16 and 23 for the end-of-life timeline. Only offers the site still
shows (status not false) are visible, so every number is about published, still-listed offers.

Method limits:
- Each page is 100 consecutive offers, a block of hours to days. Hours of the day are fine; weekdays are not (a few
  blocks decide them), so weekdays are left out.
- Prices are parsed from strings such as "3055,00" or "R$2516,55". 3,983 of 4,000 parsed.
- These are the operator's posting times and choices, not proof of what sold.

## Volume over time (live offers, from page index and dates)

| Period | Offers | Days | Per day |
|---|---|---|---|
| 26 Feb - 20 Apr 2023 | ~6,900 | 53 | ~130 |
| 20 Apr - 15 Dec 2023 | ~41,400 | 239 | ~173 |
| 15 Dec 2023 - 14 Dec 2024 | ~27,600 | 365 | ~76 |
| 14 Dec 2024 - 8 Apr 2025 | ~11,500 | 115 | ~100 |
| 8 Apr - 26 Apr 2025 | ~2,300 | 18 | ~128 |
| 26 Apr - 11 Jun 2025 | 100 | 46 | ~2 |

Within a single 100-offer block the rate swings from ~2 to ~700 per day: posting came in bursts.

## Website feed end-of-life timeline (Amazon tags per page; the WhatsApp groups kept going, see site_and_api_primary.md)

- 23-24 Mar 2025 (page 47): own tags `geral0c0-20` 91, `baby04373-20` 9.
- 8-9 Apr 2025 (page 24): mixed, own tags 39 and `geral-split-20` / `baby-split-20` 61. The switch happens here.
- 9-10 Apr (page 23): split tags 84, own 16. From 14 Apr (page 16): split tags only.
- Baby offers last seen 23 Apr 2025 (page 6). From 24 Apr: `geral-split-20` only.
- 26 Apr 2025: volume drops from ~100+/day to ~2/day. Last offer 11 Jun 2025.

## Mix by year (sample)

| | 2023 (n=2,200) | 2024 (n=1,200) | 2025 (n=600) |
|---|---|---|---|
| Amazon | 82% | 76% | 56% |
| Magalu | 16% | 9% | 8% |
| Mercado Livre | 0.7% | 8% | 28% |
| Other (AliExpress, KaBuM, Casas Bahia, Samsung, Carrefour, Nike...) | ~2% | ~7% | ~8% |
| Has a hook header | 3.5% | 14% | 51% |
| Has a coupon | 3% | 11% | 28% |

Shopee: 0 offers in the whole sample.

## Whole sample

- Category: geral 74%, baby 26%.
- Old price shown (`priceBasis` above `price`): 65% (2,616).
- Discount where shown: p25 15%, median 23%, p75 36%, p90 46%.
  Bands: under 10% 12%, 10-20% 30%, 20-30% 23%, 30-50% 28%, 50%+ 7%.
- Price: under R$50 33%, R$50-100 18%, R$100-200 16%, R$200-500 12%, R$500-1,000 7%, over R$1,000 14%.
- Free shipping flagged: 65%. Installments shown: 28%. Coupon: 9%.
- Repeats: 264 titles appear on more than one day; 526 of 4,000 rows (13%) repeat a title already in the sample,
  often the same product minutes apart with another store or coupon.

## Hour of day (America/Sao_Paulo)

```
00 52   04 0    08 118  12 36   16 305  20 298
01 9    05 0    09 301  13 181  17 397  21 333
02 4    06 0    10 227  14 357  18 404  22 99
03 5    07 45   11 123  15 393  19 258  23 55
```

- 13:00-21:59: 73%. 08:00-11:59: 19%. 12:00-12:59: under 1%. 22:00-07:59: 7%.
- A morning burst at 9-10h, an empty lunch hour, then a long afternoon and evening plateau.

Re-check with short blocks: 100-offer pages can cover only 3-8 hours in burst periods, so the hours above could
be a block artifact (like weekdays). Second sample: `perPage=10`, every 31st page from page 7 (200 blocks x 10 =
2,000 offers, 28 Jul 2023 to 27 Apr 2025, median block span 0.97 h). The API started hanging after this, so the
sample stops at page 6,176: offers before late July 2023 are not covered.

```
hour    00 01 02 03 04 05 06 07 08  09  10  11  12 13  14  15  16  17  18  19  20  21  22 23
offers  27 46  8  2  0  0  0 11 64 127 116 108  21 73 128 228 138 146 167 100 188 204 71 27
blocks   8  8  1  1  0  0  0  3 12  27  26  24   6 20  29  39  27  31  28  24  34  32 19  7
```

- 13:00-21:59: 69%. 08:00-11:59: 21%. 12:00-12:59: ~1%. 22:00-07:59: 10%.
- The 12h gap holds: 6 of 200 blocks contain any 12h offer, vs 24 at 11h and 20 at 13h.

## Other observations

- In the 2025 sample, 98 of 100 offers have `direct=false`, and every generated message links to
  `promohub.com.br/ofertas/<id>`, even when `direct=true`. Meaning of `direct` unknown.
- `redirecionazap.com/` itself returns a 404 page; only `/r/<slug>` campaign pages answer. It may be a private or
  white-label tool rather than a public product (unverified).
- Wayback Machine snapshots were not checked (archive.org needs explicit user approval in this session).
