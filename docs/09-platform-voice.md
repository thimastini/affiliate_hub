---
title: Platform voice and tone guide (brief v3)
description: The voice the hub writes in on each platform, why, and which rules code enforces. Source of truth for backend/app/llm/brief.py.
tags: [voice, tone, brief, llm, telegram, whatsapp, pinterest, instagram, tiktok, shorts]
last_verified: 2026-12-01
confidence: medium
sources:
  - docs/08-voice-and-tone.md (real posts, Dec 2026)
  - YouTube Shorts search "achadinhos shopee cozinha", Dec 2026 (titles and view counts)
  - Pinterest Help, "Como funciona a distribuição" (keywords in title, description, board)
  - Shopee Blog, "Shopee Vídeo: o que é e como usar" (vertical video, one product, product tag)
  - Instagram caption preview of ~125 chars (several marketing blogs; not documented by Meta)
  - divulganinja.com.br guides (WhatsApp groups, video copy). Low confidence: a vendor blog selling automation.
  - CONAR 2026 influencer guide; CDC art. 37 (misleading advertising)
---

# Platform voice and tone guide

**One persona everywhere: the person who digs up deals ("garimpa") and shows what they found.** The person changes register per platform, the way a real curator does: a quick alert in deal groups, a search answer on Pinterest, a friend on Instagram, a hook on video.

## Shared voice (all platforms)

| Do | Don't |
|---|---|
| Speak as the curator: "achei", "separei", "encontrei", "olha o que eu achei" | Claim use or ownership: "comprei", "uso todo dia", "tenho aqui em casa", "testei", "aprovei" (CDC art. 37; a testimonial must be real) |
| Start from the problem, end with how daily life gets better | List specs or invent features and numbers |
| Talk to "você" or the group ("gente", "quem aí") | Use brand voice or AI clichés (descubra, transforme, imperdível…) |
| Use the audience's words in moderation: achadinho, salva, prático, organizadinho | Invent urgency: "só hoje", "corre", "acaba rápido" |
| Say "precinho" or "sem gastar muito" when the price band is cheap | Write a price, discount, coupon, shipping or link |
| Praise the find ("que achado") | Write "#publi", "link na bio" or any link call. Code adds them. |

## Per platform

### Telegram and WhatsApp: the deal alert

The reader scrolls dozens of offers, so the post must be understood at a glance.

- **Kicker** (model, 2–5 words, upper-cased by code). It reacts to the find: "ACHADO PRA COZINHA!", "GAVETA ORGANIZADA NO PRECINHO". This is the line real channels open with ("BAIXOU O PREÇO!", "ACHADINHOS DO DIA!"). "BAIXOU O PREÇO" is not used: we don't keep price history, so we can't know the price dropped.
- **Headline:** the plain product name, in bold.
- **Hook:** one or two short sentences about the problem it solves. No question, no hashtags, at most one emoji.
- **Code adds:** price, link and `#publi`, in that order.

### Pinterest: the search answer

People arrive by searching for an idea. Pinterest matches the words in the title, the description and the board name.

- **Title:** the words someone would search, then the benefit. Example: "Organizador de gaveta de cozinha: tudo no lugar".
- **Description:** 2–3 calm, descriptive sentences. The first one (≤ 90 chars) repeats the main search term. It names the room and the situation. Little slang, at most one emoji.
- **Hashtags:** 2–5. Current guides say keywords drive reach and hashtags barely matter.
- No call to action. The pin itself links to the product.

### Instagram and Facebook: the friend who curates

These are the warmest, most personal posts, and the format the top achadinhos accounts use.

- **First sentence (≤ 90 chars):** must stand on its own, since it's what shows before "mais". Use either a question about the problem or "Achei…/Separei…" plus the benefit. `#publi` goes right after it.
- **Body:** 1–2 sentences on what changes day to day, in the curator's voice.
- **Ending:** a question that invites comments.
- **Emojis and hashtags:** 1–3 emojis, used as punctuation at the ends of sentences. 3–8 hashtags covering the product, the room and #achadinhos.
- **Code adds:** "🛍️ Link na bio" on Instagram and the link line on Facebook.
- **Not adopted:** "Comenta EU QUERO que eu te mando no direct". It only works if someone really answers the DMs. Revisit if a DM automation is set up.

### Short video (TikTok, Reels, YouTube Shorts, Kwai): the hook

The video shows the product in use. The text has to hold attention for the first two seconds and help the platform's search.

- **On-screen hook (≤ 50 chars):** curiosity or a problem, such as "Sua gaveta também é assim?" or "Olha o que eu achei pra cozinha".
- **Caption:** opens with the search words (what the product is and where it's used), then one short benefit. TikTok indexes captions and on-screen text.
- **Shorts title (≤ 80 chars):** search words plus the benefit. One word may be in capitals, a pattern in the top Shorts ("Achado na SHOPEE que…", "Reforme sua COZINHA…").
- **Hashtags:** 3–5, including #shopee or #achadinhos.
- **Code adds:** "🛍️ Link no perfil". YouTube doesn't allow clickable links in Shorts descriptions.

## Code-owned and enforced

| Rule | Where |
|---|---|
| Price, link, `#publi`, CTA line, upper-case kicker | `services/compose.py` |
| No price, %, link, coupon, free shipping, `#publi` | `llm/validate.py` FORBIDDEN |
| No AI clichés, invented urgency or usage claims | `llm/validate.py` BANNED |
| The first sentence of a caption or description is ≤ 110 chars, so `#publi` shows before "mais" | `llm/validate.py` LEAD_SENTENCE + `compose.PREVIEW_CHARS = 110` |
| Field lengths and hashtag counts per platform | `llm/brief.py` SECTION_SCHEMAS |

## Deliberately not done (open ideas)

- **A "tenho o produto" flag on a draft.** It would allow a real testimonial ("tô usando e aprovei"), the strongest pattern in the data. It needs a new field and a toggle in the dashboard.
- **A rating line in Telegram posts** (social proof from real data: "⭐ 4,9 · 12 mil vendidos"). Vendor guides say it helps; the all-stats template channel got no engagement.
- **"BAIXOU O PREÇO!"** needs a stored price history per product.
