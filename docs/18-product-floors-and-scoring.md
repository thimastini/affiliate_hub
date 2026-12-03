---
description: Research on the minimum rating and sales for a product the hub posts, and on how to score products (industry practice, consumer research, a proposed score checked on live Shopee data).
---

# Product floors and scoring

Researched 2026-12-03 for the categories design
([spec](superpowers/specs/2026-12-03-shopee-categories-and-discovery-design.md)).

Tags:
- **[source]**: a source states it (URL given).
- **[live]**: seen in our own Shopee API calls.
- **[inference]**: our reasoning, not tested.

## TL;DR

- **Floors: keep rating ≥ 4.5 and sales ≥ 50.**
  - It's the only concrete pair any source gives.
  - Our live Top Performing sample sits well above it.
  - A higher rating floor (4.7) has no source. It would also cut the 4.2–4.5 band where purchase likelihood peaks.
- **The score:** the industry's yardstick is **expected earnings per post** = P(click) × P(buy | click) × commission in R$.
  - We can't measure clicks yet, so the score estimates that from Shopee's data.
  - It needs three fixes:
    1. Shrink the rating by sales, so a 5.0 with 3 sales doesn't beat a 4.6 with 5,000.
    2. Score commission in **R$ per sale**, not the rate.
    3. Add small terms for discount and Loja Oficial.
- **Later:** learn from our own results. Shopee gives us no clicks (no Click Report API), so learning runs on conversions. They're sparse, so learn per category and shop, not per product.

## 1. Minimum rating and sales

### What sources say

| Source | Min rating | Min sales | Notes |
|---|---|---|---|
| DivulgaNinja, "8 critérios" (sells affiliate tools) [source] | **4.5** ("lower ratings bring returns and reversed commissions") | Prefer **500+**. **Under 50** is "poucas vendas". | Price 15%+ below market = "oferta". Read the bad reviews. https://www.divulganinja.com.br/blog/como-escolher-produtos-para-divulgar-shopee |
| Shopee blog, reviews [source] | no number | no number | Weigh the average together with the number of reviews. Prefer official and reliable shops. https://shopee.com.br/blog/avaliacoes-de-produtos-shopee/ |
| Promobit moderation [source] | none | none | A deal must be genuinely cheaper than at other stores, and the seller must pass a trust check. https://www.promobit.com.br/institucional/criterios-de-moderacao/ |
| Mercado Livre tips, E-commerce na Prática, Pelando | none found | none found | Qualitative only. |

- **No Shopee-issued minimum exists** in anything we could reach.
- The offer bots we found expose rating and sales filters but publish no default values.
- Our own [doc 05](05-content-and-niches.md) says "≥ 4.7 and thousands sold". This research found **no source for it**.

### Consumer research [source]

- **Purchase likelihood peaks at 4.2–4.5 stars and falls toward 5.0** (Spiegel Research Center, 40+ categories).
  - https://spiegel.medill.northwestern.edu/star-ratings-and-review-content/
  - Caveat: the study was industry-funded (PowerReviews data), with no sample size published.
- Ratings are J-shaped: 72–78% of Amazon ratings are 4 stars or more, from self-selection. So the average alone is a weak quality signal (Hu, Pavlou et al.). https://cacm.acm.org/?p=26189

### Our live data [live]

Shopee's Top Performing list, 15 products (2026-12-03):
- Sales: lowest **103**, median about **1,900**.
- Rating: 14 of 15 at **4.6 or higher**. One at 4.3 (433 sales).

### Verdict

- **Keep rating ≥ 4.5, a rating present, and sales ≥ 50 as hard floors.**
- Make "500+ sales" a preference through the score, not a floor.
  - A floor of 500 would drop good new products in niche subcategories.
  - The score already ranks the proven ones first.
- **Unknown:** whether `sales` is lifetime or recent, and whether it counts cancelled orders. Shopee's doc doesn't say. Check it in the build's probe by comparing it with the number shown on the product page.

## 2. How to score

### Industry practice [source]

- **Affiliate yardstick: EPC (earnings per click).**
  - EPC = CTR × conversion rate × order value × commission %.
  - Per post, that's expected earnings = P(click) × P(buy | click) × **commission in R$**.
  - Sources: https://www.shopify.com/blog/affiliate-marketing-metrics, https://getlasso.co/what-is-epc-in-affiliate-marketing/
- **Ratings with uneven volume:** rank by a *shrunk* rating, not the raw average.
  - IMDb-style weighted rating: R_adj = (v·R + m·C) / (v + m), where v = votes, m = a damping constant, C = the typical rating.
  - Wilson and Dirichlet lower bounds (Evan Miller) need per-star counts, which Shopee doesn't give us.
  - Sources: https://www.evanmiller.org/how-not-to-sort-by-average-rating.html, https://www.evanmiller.org/ranking-items-with-star-ratings.html
- **Discount:**
  - Purchase intent rises with discount up to about 50–60% off, then flattens.
  - Nothing measures click-through on deal posts.
  - So discount is a weak signal: give it a small weight with a cap.
- **Deal sites** (Slickdeals, Pepper) don't publish their formulas. Staff review plus votes decide.

### Today's score

0.3 × rating (3–5 → 0–1) + 0.3 × log sales + 0.3 × commission **rate** (capped at 15%) + 0.1 × price band (R$ 20–80).

Its problems:
- **Rating with no volume.** The raw rating is used no matter how few sales back it, so a 5.0 with 3 sales gets full marks there.
- **The rate cap hides what we earn.**
  - Every product at 15% or more ties: 15% and 58% score the same.
  - Rate ignores price. 13% of R$ 18.89 is R$ 2.46; 9% of R$ 199.99 is R$ 18.00.
- **No discount, no shop trust.**

### Proposed score (all terms 0–1, total ≤ 1, so pinned products still rank first)

| Term | Weight | Formula | Why |
|---|---|---|---|
| Trust | 0.25 | R_adj = (sales·R + 100·4.5) / (sales + 100), mapped from 4.0–4.8 to 0–1 | Shrunk rating (IMDb-style, sales standing in for review count). Anything above 4.8 counts the same, per the 4.2–4.5 peak. |
| Demand | 0.30 | log10(sales + 1) / 5 (as today) | Proven sellers. 100k sales = 1. |
| Earnings | 0.25 | log(1 + commission R$) / log(1 + 20) | Commission R$ per sale is the money part of EPC. A log so R$ 30 items don't swamp everything. R$ 20 or more = 1. |
| Price band | 0.10 | as today | Stands in for P(buy) on impulse prices (doc 05). It's a heuristic with no source. |
| Discount | 0.05 | min(discount % / 60, 1) | A weak signal, capped where the research flattens. |
| Loja Oficial | 0.05 | 1 if `shopType` has 1 | Trust. Shopee's blog says to prefer official shops. |

- The constants are [inference], set by hand.
- m = 100 and C = 4.5 should be re-checked against a category's real average once the hub stores enough products.
- `MIN_SCORE` 0.3 is unchanged.

### Checked on live data [live]

The 15 Top Performing products, plus two made-up edge cases, under both scores:

| # | Today | Score | Proposed | Score | Commission R$ |
|---|---|---|---|---|---|
| 1 | Jogo de chaves | 0.92 | Creatina (Loja Oficial) | 0.86 | 10.37 |
| 2 | Creatina | 0.91 | Espelho | 0.81 | 10.40 |
| 3 | Espelho | 0.88 | Jogo de chaves | 0.81 | 5.51 |
| 4 | Cascata LED | 0.88 | Kit Vonixx (Loja Oficial) | 0.80 | 14.58 |
| 5 | Alvejante | 0.86 | Parafusadeira | 0.79 | 12.48 |
| … | | | | | |
| 13 | Hidratante (4.3) | 0.75 | Taças | 0.64 | 2.46 |
| 14 | *5.0 with 3 sales* | 0.74 | Utensílios silicone | 0.62 | 3.97 |
| 15 | *4.5 with 60 sales* | 0.73 | Hidratante (4.3) | 0.61 | 12.34 |
| 16 | Fatiador | 0.73 | *4.5 with 60 sales* | 0.57 | 7.98 |
| 17 | Panelas (R$ 199.99) | 0.67 | *5.0 with 3 sales* | 0.50 | 7.98 |

What changes:
- The thin 5.0 drops to the bottom.
- Low-earning items fall, such as Taças at R$ 2.46 a sale.
- Products that earn R$ 10–18 a sale rise, such as Panelas from 17th to 7th, even outside the price band.

## 3. Learning from our own results (later, its own design)

- **What we can measure:**
  - Shopee doesn't expose clicks (no Click Report API).
  - Telegram shows none.
  - Pinterest's API reports outbound clicks per Pin.
  - Conversions come per sub-ID (post), and doc 17 item 6 makes them richer.
- **How:**
  - Thompson sampling: keep Beta(1 + sales, 1 + posts − sales) per **category and shop**, draw from each, and weight the score by it.
  - Per product is too sparse, since a product is posted a few times at most.
  - Source: https://arxiv.org/abs/1707.02038
- **Diversity:** cap posts per shop per day, so one shop can't take every slot. This is an [inference], cheap to do now.
- **When:** after richer conversions (doc 17 item 6) have a few weeks of real sales.

## Gaps

- No Shopee-specific study links rating or sales to conversion. The Spiegel finding is cross-category and industry-funded.
- Whether `sales` is lifetime or recent (see above).
- No verified EPC benchmarks by category for Brazil.
