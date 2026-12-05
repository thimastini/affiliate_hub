---
title: Faceless affiliate marketing in Brazil - overview and launch plan
description: Entry point for the research. Key findings, the recommended strategy, decisions to make now, a 90-day launch plan, the operating rhythm and the risks.
tags: [overview, strategy, launch-plan, brazil, shopee, pinterest, faceless]
last_verified: 2026-12-01
confidence: medium
sources:
  - docs/01-shopee-brasil-affiliate.md
  - docs/02-other-affiliate-programs.md
  - docs/03-pinterest-playbook.md
  - docs/04-other-channels.md
  - docs/05-content-and-niches.md
  - docs/06-compliance-legal-tax.md
  - docs/07-automation-and-apis.md
  - research_notes/Faceless affiliate marketing Brazil/
---

# Faceless affiliate marketing in Brazil: overview and launch plan

**Context:** Brazil-based, Shopee BR affiliate already approved, faceless content, full-time, and the plan is to automate heavily from this repo. Research date: **1 Dec 2026**.

## Files

| File | What's in it |
|---|---|
| [01-shopee-brasil-affiliate.md](01-shopee-brasil-affiliate.md) | Payouts, withholding, commission model, forbidden practices, native integrations, dashboard checklist |
| [02-other-affiliate-programs.md](02-other-affiliate-programs.md) | Mercado Livre, Amazon, TikTok Shop, Magalu, AliExpress, others, and which to add next |
| [03-pinterest-playbook.md](03-pinterest-playbook.md) | Pinterest rules, setup, pin specs, cadence, AI-label risk, measurement |
| [04-other-channels.md](04-other-channels.md) | Instagram/Facebook, Shopee Video, Shorts, TikTok, Kwai, WhatsApp, Telegram, deal sites, SEO, and the recommended stack |
| [05-content-and-niches.md](05-content-and-niches.md) | Originality rules, faceless formats, tools, niche and product selection, 2027 calendar, economics |
| [06-compliance-legal-tax.md](06-compliance-legal-tax.md) | CONAR 2026, CDC, copyright, AI, LGPD, CPF vs CNPJ, MEI debate, checklist |
| [07-automation-and-apis.md](07-automation-and-apis.md) | Shopee Open API, platform APIs and limits, tracking, build order for this repo |
| `research_notes/…/` | Raw sourced notes behind 03, 04 and 07 |
| [brand/README.md](brand/README.md) | The Grabby (@grabbybr) identity: logo files, colours, type, voice and social use |

**Confidence tags used throughout:** **[official]** = the platform's or government's own page; **[secondary]** = press or blogs; **[unverified]** = sources conflict or only one weak source. Commission percentages are the least reliable data in the whole set, so always read them from your dashboards.

## Key findings

1. **Shopee is now tagged natively almost everywhere that matters in Brazil:** Instagram (Jul 2026), Pinterest (Sep 2026), YouTube Shopping (Nov 2025, needs 5k subscribers + YPP), Facebook (2025, availability to confirm), plus Shopee Video inside the app. **Native tags beat pasted links** on conversion, policy safety and image rights.
2. **Pinterest is a sound first channel.** There's an official Shopee integration with auto-applied affiliate links, search-driven and long-lived reach, and an audience (about 36M Brazilians, skewing to adults 18-34 into home, fashion and beauty) that matches "achadinhos". But it's **slow**, so pair it with Reels and Shopee Video for fast feedback.
3. **The real threat to faceless accounts is originality enforcement, not facelessness.** YouTube (Jul 2025), Meta (Jul 2025), TikTok and Pinterest all demote or demonetize reposted, mass-produced or unlabelled AI content. Win with **your own hands-only footage** of products you bought.
4. **Disclosure is now explicit law-adjacent practice.** CONAR's 2026 guide treats **affiliate links as advertising**, with disclosure that is **visible without tapping "ver mais"**. CDC art. 36 requires ads to be immediately identifiable.
5. **Taxes from the first real: Shopee withholds 11% INSS + IRRF** from pessoa-física affiliates. CNPJ affiliates must issue NFs, and **since about Aug 2026, one NFS-e per brand for Comissão Extra**. Whether affiliates can be **MEI is genuinely disputed**, so see a contador before opening a CNPJ.
6. **Owned channels are cheap insurance.** A Telegram channel plus a WhatsApp **Channel** ("achadinhos do dia") is the easiest thing to automate fully and survives any one platform ban. WhatsApp **Communities forbid promotions**, and groups carry spam-ban and LGPD risk.
7. **Automation path:** the Shopee Affiliate Open API (products, short links with sub-IDs, conversion reports) is the backbone. Social APIs need audits or reviews before public posting (TikTok, YouTube, Pinterest Standard). **Whether native Shopee tags can be applied through any API is unknown**, which is the main design question for this repo.
8. **Second program: Mercado Livre** (up to 16%, high trust, YouTube Shopping partner, but no link API). Then Amazon (24-hour cookie; PA-API replaced by Creators API). TikTok Shop only if TikTok becomes core.

## Strategy in one paragraph

Pick **one umbrella niche, "casa, cozinha e organização"**. Buy the products you'll push and film them **hands-only**. Turn each product into **one vertical video + 3-5 fresh pin designs**. Publish through **Shopee's native integrations first** (Pinterest, Instagram Reels, Shopee Video), cross-post videos to Facebook, Shorts, TikTok and Kwai, and feed an owned **Telegram + WhatsApp Channel** with daily deals. Disclose on every post. Track every post with a **sub-ID**, double down on what converts, and automate in the order of fewest approvals (see [07](07-automation-and-apis.md)).

## Decisions to make now

| Decision | Recommendation | Why |
|---|---|---|
| Niche | **Casa/cozinha/organização** | Evergreen, demo-able, R$ 20-80 impulse range, core Pinterest category, few compliance traps |
| Brand | **Grabby (@grabbybr)** on every platform, with the claw logo instead of a face ([brand guide](brand/README.md)) | Consistency, and easier to recover from a single-platform ban |
| CPF or CNPJ | **Start as CPF** (accept the INSS + IRRF withholding). **Book a contador** to compare once income is steady. | The MEI question is disputed, and the per-brand NF rule adds overhead |
| Sample budget | Monthly budget for the 10-20 products you'll push | Original footage is the core asset |
| Second program | Mercado Livre in month 2-3 | Diversification without changing channels |

## 90-day launch plan

**Weeks 1-2: foundation**
- Go through the dashboard checklist in [01](01-shopee-brasil-affiliate.md) (payout minimum, terms, sub-IDs, Open API access, integrations).
- Create the brand on Pinterest (business account), Instagram (professional), Facebook page, YouTube, TikTok, Kwai, a Telegram channel and a WhatsApp Channel. Connect Shopee where it's offered.
- Build the keyword sheet, 8-15 Pinterest boards and Canva templates (pin, reel cover, deal card), all carrying the disclosure line.
- Shortlist 30 products. Order 10-15 samples.
- **12.12 / Natal (Dec 2026):** post gift-guide Reels and deal-channel posts. Don't expect Pinterest to rank in time, so start **2027 seasonal pins** instead (Volta às aulas, Carnaval, Dia do Consumidor).
- Repo: Shopee API client + product scorer (step 1 in [07](07-automation-and-apis.md)).

**Weeks 3-6: production rhythm**
- **Pinterest:** 3-5 fresh pins/day, ramping toward 10+.
- **Reels + Shopee Video:** 1-2/day, cross-posted to Facebook Reels, Shorts, TikTok and Kwai (clean files, new hook per platform).
- **Deal channels:** 3-8 posts/day.
- Repo: short links with sub-IDs, Telegram auto-posting, pin renderer. Apply for Pinterest API Standard access.

**Weeks 7-12: measure and focus**
- Weekly review by sub-ID: commission per post, per channel, per product, per format.
- Cut the bottom half of formats and products. Make more variants of the winners.
- Add **Mercado Livre**. Start a simple site/blog for comparisons. Prepare Dia do Consumidor (15 Mar) and Dia das Mães (9 May 2027) content 4-8 weeks ahead.
- Repo: nightly conversion import → performance table → scorer feedback.

**Day-90 checkpoint (use your own data):** which 1-2 channels produce most commission per hour worked? Is Pinterest's impression curve rising? Is it time to talk CNPJ with the contador? Should you split off a second niche?

## Weekly rhythm (full-time)

| Day | Focus |
|---|---|
| Mon | Product research and scoring, plan the week's 10-15 products, check campaign calendar and Comissão Extra |
| Tue | Film (batch all products: hands-only demos, before/after, b-roll) |
| Wed | Edit videos, write captions with disclosure |
| Thu | Design pins (bulk), schedule a week of pins and posts |
| Fri | Metrics review by sub-ID, update the scorer, plan next week's tests |
| Daily, ~30 min | Deal channels, reply to comments and DMs, check for policy notices |

## Risks to manage

| Risk | Mitigation |
|---|---|
| Account restriction for spam or unoriginal content | Original footage, fresh pins, no reposts, gradual ramp-up, no shorteners on Pinterest |
| Commission rate cuts (Shopee changes terms often) | Multiple programs (ML, Amazon), owned channels, track effective commission monthly |
| Undisclosed-link complaints (CONAR, Procon, Idec) | Disclosure injected by code on every post |
| Copyright claims | Own media and native product cards only |
| Tax surprises | Track withholdings from month 1, see a contador before a CNPJ, carnê-leão for foreign income |
| Platform dependence | Telegram + WhatsApp Channel + a site as owned fallbacks, plus backups of all media |
| Slow Pinterest traction | Run Reels and Shopee Video in parallel for faster feedback, and judge Pinterest at 90+ days |

## Top open questions (to settle in week 1 by looking, not by guessing)

1. Shopee BR **base commission per category** and the **current payout minimum** (R$ 30 vs R$ 10).
2. Shopee terms on **paid boosting**, **WhatsApp/Telegram groups** and **shorteners** (help article 76443).
3. Eligibility for the **Instagram/Pinterest/Facebook** Shopee integrations, and whether their sales carry **sub-IDs**.
4. Whether native product tagging is possible **through any API**.
5. The official **Shopee Open API doc** (signature, rate limits, automation terms).
6. **MEI vs ME**, CNAE and service code, from a contador.

## How this research was done

Seven research tracks were planned. Three ran as parallel research agents (Pinterest, other channels, automation APIs) and wrote the sourced notes in `research_notes/`. The other four (Shopee BR, other programs, compliance/tax, content/niches) were researched directly with web searches plus a fetch of Shopee's official blog pages, because those agent launches were blocked. Several official pages (Shopee terms, Pinterest policy pages) render with JavaScript or returned 404, which is why some rules carry secondary-source tags. **Re-verify anything marked [secondary] or [unverified] before you rely on it.**
