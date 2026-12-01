---
title: Voice and tone review (real affiliates vs our AI copy)
description: How Brazilian affiliates and achadinhos creators actually write on Instagram, TikTok, Telegram and Pinterest, how the hub's AI copy compares, and what to change in the brief.
tags: [voice, tone, copywriting, achadinhos, brief, llm]
last_verified: 2026-12-01
confidence: medium
sources:
  - Instagram Reels captions via Google (maddumagalhaes, amandadomenico, deapeople, mayaradamile, instadapaolla, estilojuly, 503_meuape, achadinhosdafafa_fafa, lizz.dicasshow, ofertasdade), Dec 2026
  - TikTok captions via Google (Shopee Brasil, Gabriel Freitas, garimpodamah_, Achadinhos da Nika, ClickDeOfertas), Dec 2026
  - Telegram channels t.me/s/promobit, t.me/escolhasegura, t.me/shopee_br, t.me/s/achadinhosminhacasa, Dec 2026
  - Pinterest pins (search "achadinhos shopee cozinha / casa organização"), Dec 2026
  - backend/scripts/eval_llm.py outputs and live drafts on hub.fiders.com.br, Dec 2026
---

# Voice and tone review

**Bottom line:** our AI copy already sounds natural and avoids the obvious AI tells. But it speaks like a **neutral narrator describing a product**. The accounts that perform speak like **a person who curated this for you** ("separei", "achei", "encontrei"), close with **an action that matches how the link is delivered**, and on deal channels use **a short kicker that says why this post exists now**. Those three gaps are what to fix. Examples are short excerpts and the engagement shown is what Google listed.

## 1. How real affiliates write, by platform

### Instagram Reels (achadinhos pages)

| Account | Engagement | Excerpt |
|---|---|---|
| maddumagalhaes | 29.3K likes | "Encontrei esses achadinhos incríveis na Shopee e o melhor: sem gastar uma fortuna!" |
| maddumagalhaes | 6.2K likes | "Separei achadinhos da Shopee que deixam sua casa muito mais aconchegante! 🕯️" |
| mayaradamile | 25.9K likes | "COMENTA GRUPO e venha para o nosso VIP no WhatsApp!" |
| amandadomenico | 4.6K likes | "selecionei achadinhos da Shopee que dão aquele plot twist na decoração" (all lower case) |
| deapeople | 2.2K likes | "achadinhos… que eu tenho aqui em casa! … com precinhos maravilhosos! Gostaram, people?" |
| instadapaolla | 180 likes | "Comenta 'BANHEIRO' aqui embaixo que eu te envio os links direto na DM! 🛍️✨" |

**Patterns:**
1. **First person singular, the curator:** "separei", "encontrei", "selecionei", "achei". It reads as *someone picked this for you*. The strongest accounts also say "tenho aqui em casa", which is only honest when it's true.
2. **Opening: a benefit plus a price frame.** "deixam sua casa mais aconchegante", "sem gastar uma fortuna", "precinhos". It's affordability, not exact prices.
3. **Closing with a keyword comment:** "Comenta CASA/QUERO/DECOR que eu te mando o link". It drives engagement and gets the link delivered by DM. "Salva esse post" and "Me segue" are common add-ons.
4. **Warm, slightly hyperbolic vocabulary:** "incríveis", "maravilhosos", "plot twist", "dar vida", "aconchegante", "elegante". The superlatives are about the *find*, never invented specs.
5. **Addressing the audience as a group:** "Gostaram, people?", "vocês". Not "você" in the abstract.
6. **Emojis as punctuation, 1–3 per caption:** 🛍️ ✨ 🧡 🕯️, usually at the end of a sentence.

### TikTok

| Account | Views | Excerpt |
|---|---|---|
| Shopee Brasil | 2.2M | "amamos vídeos de organização! ela arrasou nos achadinhos… 💅🧡" |
| Gabriel Freitas | 45.5K | "Quem aí ama deixar a cozinha organizada? Nesse vídeo eu te mostro…" |
| garimpodamah_ | 730 | "Achadinhos da Shopee por menos de R$30" |
| (title pattern) | — | "5 achadinhos Shopee para facilitar o dia a dia na cozinha" |

**Patterns:**
- **An opening question to a group:** "Quem aí…?". This works as both the on-screen hook and the caption opener.
- **List and price-band titles:** "5 achadinhos…", "por menos de R$30", "até R$50".
- The tone is playful, with slang like "arrasou" and "amamos".

### Telegram and WhatsApp deal channels

| Channel | Excerpt |
|---|---|
| EscolhaSegura | "BAIXOU O PREÇO!" / "ACHADINHOS DO DIA!" / "cupons shopee renovados! corre que acaba rápido" |
| Shopee Brasil (official) | "Seleção de achadinhos no precinho!" / "Já corre pro app…" |
| Promobit (200–4K views) | "➡️ product / ✅ R$ 489 😱😱 / 🏷 Cupom: … / 🛒 link" |
| achadinhosminhacasa (1–2 views) | "❌ De R$ 999 / ✅ Por R$ 429 / 🔥 57% OFF / ⭐ Nota 4.8" |

**Patterns:**
- **A one-line all-caps kicker** that says *why now*: "BAIXOU O PREÇO!", "ACHADINHOS DO DIA!".
- Urgency appears **only when there's something real behind it**, like a coupon running out or a campaign hour.
- The product line is the plain product name. The emotion goes in the reaction emoji (😱😱).
- No storytelling; speed is the value. The robotic template with stats gets no engagement.

### Pinterest

- Titles lead with a **benefit or feeling**: "Lavanderia organizada, mente leve! ✨", "Processador de alimentos potente e barato".
- Descriptions are **2–3 warm sentences + a question + Portuguese hashtags**: "Me conta: qual cantinho da sua casa você gostaria de transformar?"

## 2. Our AI copy against these patterns

Samples from the model comparison and live drafts:

> **Telegram:** "➡️ Organizador de gaveta de cozinha / Cada colher no seu lugar, sem aquela bagunça na gaveta…"
> **Instagram:** "Quem nunca perdeu a espátula no fundo da gaveta? #publi 🥄 Esse organizador coloca cada utensílio no seu lugar… Qual utensílio você mais perde na gaveta?"
> **Video hook:** "Sua gaveta de cozinha é um caos?"

| Trait | Real top accounts | Our copy | Verdict |
|---|---|---|---|
| Natural pt-BR, short sentences | ✔ | ✔ | Good |
| Problem → result framing | ✔ | ✔ ("sem aquela bagunça") | Good |
| Opening question to the reader | ✔ ("Quem aí…?") | ✔ ("Quem nunca…?", "Sua gaveta é um caos?") | Good |
| **Curator voice in first person** ("separei", "achei") | ✔ almost always | ✘ neutral narrator ("Esse organizador coloca…") | **Gap** |
| **Closing action** tied to how the link arrives | ✔ "Comenta X que eu te mando" / "link na bio" | ✘ only an engagement question | **Gap** |
| **Telegram kicker** ("ACHADINHO DO DIA!", "BAIXOU O PREÇO!") | ✔ | ✘ goes straight to the product | **Gap** |
| Affordability frame ("precinho", "sem gastar uma fortuna") | ✔ | rare (we only send a price band) | Gap, small |
| Group address ("gente", "vocês", "people") | ✔ | ✘ always "você" | Small gap |
| Warm superlatives about the find ("incrível", "maravilhoso") | ✔ | mostly avoided | Deliberate. Allow sparingly. |
| Invented urgency ("corre que acaba") | only when real | banned | Keep banned unless backed by data |
| Testimonial ("tenho aqui em casa", "uso todo dia") | ✔ top accounts | banned | **Keep banned unless you own the product** (CDC/CONAR) |
| Emoji use | 1–3, as punctuation | ≤ 2 | Good |
| Disclosure | mostly hidden in hashtags (non-compliant) | `#publi` in the visible part | Better than the market |

## 3. Recommended changes to the brief (v3)

1. **Curator voice:** write in the first person singular as the person who curated: "separei", "achei", "encontrei", "olha o que eu achei". **Never** claim use or ownership ("tenho em casa", "uso todo dia") unless the draft is marked "tenho o produto" (see 6).
2. **A closing action per platform that matches how the link arrives:**
   - **Instagram/Facebook with the Shopee product tag:** "Toca na sacolinha 🛍️ pra ver" or "Tá marcado no post".
   - **Without a tag:** "Link na bio".
   - **"Comenta X que eu te mando"** only if you'll really answer by DM (manually or with an automation). Make it an Ajustes setting, off by default.
   - **TikTok/Kwai:** "Link no perfil". **Pinterest:** an engagement question and nothing else.
3. **A Telegram/WhatsApp kicker line.** Correction: an earlier version said code could pick "BAIXOU O PREÇO!" from offer history. We don't store price history (offers hold commission only, and the product price is overwritten), so v3 has the model write a short kicker that reacts to the find, and code upper-cases it. See [09-platform-voice.md](09-platform-voice.md).
4. **Affordability words allowed from the price band:** "precinho", "baratinho" and "sem gastar muito" when the band is "barato". Never a number.
5. **Group address and slang allowed:** "gente", "vocês", "quem aí". Light slang such as "arrasou", "salva demais" or "plot twist", in moderation. Superlatives about the find are allowed ("achado incrível") but never about specs.
6. **An optional "tenho o produto" flag on the draft.** When you bought and tested it (the content strategy recommends filming your own samples), the model may use the testimonial voice ("tô usando e aprovei"), which is the strongest pattern in the data and stays honest.
7. **Keep as is:** no invented urgency, no invented numbers, no prices or links from the model, short sentences, 1–3 emojis.

The defined voice per platform, and what v3 adopted, is in [09-platform-voice.md](09-platform-voice.md).

**How to validate:** run `scripts/eval_llm.py` with v2 against v3 on the same 8 products, and judge them side by side for the curator voice and closing action. Keep v3 only if the quality checks still pass and it reads more like the accounts above.
