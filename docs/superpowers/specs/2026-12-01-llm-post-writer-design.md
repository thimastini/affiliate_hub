---
title: LLM post writer - design
description: Free OpenRouter models write each draft's copy for Telegram/WhatsApp, Pinterest, Instagram/Facebook and short-video platforms from a structured brief, returning JSON. A paid pool is the fallback, with a dashboard alert when it's used.
tags: [design, spec, llm, openrouter, copywriting, drafts]
status: approved
last_verified: 2026-12-01
---

# LLM post writer: design

## Intent

Today every post comes from a fixed template ("<b>title</b> / price / link"). Research showed that rigid-template deal channels get 1–2 views per post, while channels that read like a person ("➡️ product / ✅ R$ 489 😱😱 / 🛒 link") get hundreds. Pinterest and Instagram posts that perform lead with a benefit or emotion and talk to the reader. Readers also notice AI-sounding text ("é IA ou não?").

The owner wants posts that **feel natural, in the language Brazilian deal audiences are used to**. The copy is written by **free OpenRouter models** from a well-structured brief, and the model answers in **JSON** so the hub can parse it and place each piece on its platform.

## Goals

1. **One model call per draft** produces copy in four writing styles that cover nine platforms:

   | JSON key | Platforms | Fields |
   |---|---|---|
   | `message` | Telegram (published by the hub), WhatsApp | `headline` (≤ 80), `hook` (≤ 220) |
   | `pinterest` | Pinterest | `title` (≤ 100), `description` (≤ 450), `hashtags` (3–8) |
   | `social` | Instagram, Facebook | `caption` (≤ 700), `hashtags` (3–10) |
   | `video` | TikTok, Reels, YouTube Shorts, Kwai, Shopee Video | `on_screen_hook` (≤ 60), `caption` (≤ 300), `shorts_title` (≤ 90), `hashtags` (3–8) |

2. **Two model pools**, editable in Ajustes. Each is an ordered list of OpenRouter model ids:
   - **free**: tried first, in order.
   - **paid**: used **only when every free model failed**.
   - The initial 3 + 3 are chosen by a measured comparison (goal 7).
3. **Fallback chain:** free pool → paid pool → today's template. A draft is never blocked.
4. **Alert banner** on every page whenever a paid model or the template fallback was used since the owner last acknowledged it ("Entendi"). The banner shows how many times, the last error, and links to Ajustes.
5. **Draft generation at draft time** (approach A): `build_drafts` writes the copy for each new draft.
6. **Regenerate on a draft:** a `[Grátis | Pago]` toggle plus a **Gerar de novo** button. It calls only the chosen pool (no cross-pool fallback) and replaces the draft's copy.
7. **Model and prompt comparison** run against the live key on the VPS:
   - candidates × prompt variants × a fixed set of sample products
   - scored automatically on valid JSON/schema, rule violations, lengths and latency, plus my read of naturalness in Portuguese
   - the result picks the starting 3 free + 3 paid and the prompt version, and is written up in `docs/`

## Non-goals

- Automatic publishing to platforms other than Telegram (unchanged).
- Images and video. This is copy only.
- Per-niche or per-platform prompt editing in the UI. The brief lives in code and is versioned.
- Paying for the free tier's higher limits.

## Anti-goals

- The model invents **prices, discounts, percentages, coupons, links**, or claims not in the facts. The price stamp and link are always inserted by code.
- Copy that reads like AI ("descubra", "transforme sua rotina", "imperdível", "revolucionário", a wall of emojis).
- Fake testimonials ("comprei e amei"), health or result promises, or invented urgency ("só hoje").
- A disclosure that depends on the model. The "📢 Publi · link de afiliado…" line stays code-injected on every platform's text.
- Paid models being used silently.

## Behaviour

- **Facts sent to the model:** product title, price (for context only: "never write it"), rating, units sold, shop name, niche name and keywords, and the target audience ("brasileiros que seguem páginas de achadinhos para casa").
- **Brief (system prompt):**
  - persona: a Brazilian curator of an "achadinhos" page
  - voice: informal "você", short sentences, light colloquial terms used in the niche
  - style guidance per JSON key, with examples drawn from the research
  - hard rules: the anti-goals above and a banned-phrases list
  - output rules: only JSON matching the schema
- **Request:** OpenRouter Chat Completions with `response_format` `json_schema` (strict) when the model supports it, `json_object` otherwise. Temperature ≈ 0.8. Timeout 45 s. `usage: {include: true}` to record cost.
- **Validation:** parse the JSON, then check:
  - the schema and length limits
  - no `R$`, `%`, URLs, "frete grátis", "cupom" or banned phrases

  A failure counts as a model failure, and the next model is tried. HTTP 429, 5xx and timeouts also move to the next model.
- **Final text composition** (code, per platform):
  - **Telegram:** disclosure, then `➡️ <b>headline</b>`, hook, `✅ R$ 29,90 (preço visto em 01/12)`, `🛒 link`
  - **WhatsApp copy:** the same with `*bold*` and `[link]`
  - **Other platforms:** disclosure first, then the model's text and hashtags. No link, because Pinterest, Instagram, Facebook and YouTube use the native Shopee product tags.
- **Logging:** every attempt is stored in `llm_calls` (draft, model, pool, ok, error, latency, tokens, cost, created_at). The banner and Ajustes read from it.
- **Config:** `Setting["llm"] = {free: [...], paid: [...], paid_enabled: true}`. `OPENROUTER_API_KEY` goes in the hub's `.env`, copied server-side from the existing droplets key. With no key, generation is skipped and the template is used, with the banner explaining why.
- **Draft data:** a new `Draft.content` JSON holds the four styles plus `{model, pool, prompt_version, generated_at}`. `Draft.text` becomes the Telegram `hook`, which is editable as today. The headline is editable too.
- **Dashboard:**
  - **Rascunhos:** the Telegram preview uses the new composition. A "Outras plataformas" section shows each style with a **Copiar** button. A `[Grátis | Pago]` toggle sits next to **Gerar de novo**.
  - **Ajustes:** two ordered lists (free, paid) for adding, removing and reordering models, plus a paid-enabled switch and the last 20 calls with model, outcome and cost.
  - **Global banner:** shown while there are unacknowledged paid or template events.

## Constraints

- The OpenRouter free tier has low daily request limits and its model list changes often. That's why the hub uses ordered pools, plus a check in Ajustes that reports when a configured model no longer exists.
- Free models may not support strict JSON schemas, so validation in code is the real gate.
- Repo rules: work on `main`, commit and push every change, TDD.

## Approaches considered

| Approach | Trade-off | Decision |
|---|---|---|
| **A. Write at draft time, regenerate on demand** | Drafts arrive ready to review. About 5–15 calls a day. | **Chosen by owner** |
| B. Write only on demand | Fewer calls, but every review waits, and the scheduled job can't produce finished posts | Rejected |
| One call per platform | Somewhat better focus per platform, but 4× the calls against free-tier limits | Rejected in favour of one call returning 4 styles |

## Decided by the owner

- Copy for all platforms now (four styles covering nine platforms).
- Free models first, with Gemma 4 31B (free) as a starting candidate. Paid fallback uses the cheapest model that does the job.
- Configurable free and paid pools, paid used only when no free model works, and a banner when it happens.
- A regenerate button with a free/paid toggle on each draft.
- Test models and prompts to choose the best 3 per pool.

## My calls (correctable)

- One JSON answer with four styles. Price, link and disclosure are always inserted by code.
- Banned-phrase and number checks run in code. A failed check moves on to the next model.
- Regenerate uses only the chosen pool, with no automatic cross-pool fallback, so the toggle means what it says.
- The banner stays until acknowledged, not just for 24 h.
- The comparison runs on the VPS so the API key never leaves the server, and its report is committed to `docs/`.

## Builder-check answers (my calls)

- **The comparison runs first (plan task 1), done by me over SSH on the VPS.** Its results set the pool defaults before any UI work. The free Gemma id is `google/gemma-4-31b-it:free` (confirmed in the OpenRouter model list on 2026-12-01). I judge naturalness from the outputs, and the owner can override the lists in Ajustes at any time.
- **WhatsApp link:** the WhatsApp copy ends with `🛒 [cole o link]`. Only Telegram posts get tracked links, created at publish time, and **attribution is unchanged**. Tracked links for manually posted channels are a possible later feature.
- **Paid spend cap:** `Setting["llm"].paid_daily_cap` defaults to **100 paid calls a day** (about $0.05 at Gemma 31B prices). Past the cap the template is used, and that also raises the banner.
- **Regenerate:**
  - Allowed on `pending`, `approved` and `failed` drafts.
  - It replaces the AI copy, including a hand-edited headline or hook, and the UI says so next to the button. No browser confirm dialog.
  - Drafts without `content` (made before this feature) show **Gerar texto** instead.
- **In `build_drafts`:** drafts are committed first, then a second pass generates copy for each new draft, one at a time, with no database lock held during model calls. A template-fallback draft is retried only through the regenerate button.
- **Banner state:**
  - `Setting["llm_alert_ack_at"]` (global timestamp).
  - The banner counts `llm_calls` rows newer than that timestamp with `pool` in (`paid`, `template`).
  - The no-key and cap-reached cases are logged as `template` rows with the reason in `error`.

## Owner additions at approval

- **The comparison uses real Shopee products,** collected from shopee.com.br in the owner's Chrome: title, price, rating, units sold and shop. Product facts only, no personal data. Saved as a fixture in `backend/scripts/eval_products.json`.
- **Separate price and link fields on each draft,** editable independently of the post text:
  - `Draft.price_override` (decimal, optional): when set, it's the price shown on every platform, stamped with the date it was entered (`price_set_at`).
  - `Draft.link_override` (URL, optional): when set, it's the link published on Telegram and shown in the WhatsApp copy, instead of the generated tracked link. The publish job uses it as given, so attribution through our sub-ID is lost for that post, and the UI says so.
  - Empty fields mean today's behaviour: the product's latest price and a generated tracked link.
  - Editing either field never touches the AI copy, and regenerating the copy never touches these fields.
  - Validation: price > 0, and the link must be `https://`.

## Disclosure pattern (owner request: shorter, per platform)

Research basis:
- CONAR's 2026 guide accepts the platform's own paid-partnership label, or `#publi` / `#publicidade`, on the first screen (visible without "mais").
- A disclosure hidden in the bio or among hashtags doesn't count.

Real disclosing affiliates write `#PUBLI | Link de afiliado Shopee` as the first line (Instagram, Dec 2026 sample). The long sentence is replaced by this short, code-injected prefix per platform, plus a reminder in the UI to switch on the platform's own label where one exists:

| Platform | Code-injected text | Platform tool to switch on (UI reminder) |
|---|---|---|
| Telegram, WhatsApp | First line: `#publi | link de afiliado {Loja}` | none |
| Pinterest | Description starts with `#publi | link de afiliado {Loja}` | none found |
| Instagram, Facebook | Caption's first line: `#publi | link de afiliado {Loja}` | "Parceria paga" label |
| TikTok, Kwai, Shopee Video | Caption's first line: `#publi | link de afiliado {Loja}`; on-screen text has a `#publi` line above the hook | TikTok "Divulgação de conteúdo" (promotional) |
| YouTube Shorts | Description's first line: `#publi | link de afiliado {Loja}` | "Inclui promoção paga" |

Constants live in one module (`compose.DISCLOSURES`) so wording changes in one place. The model never writes the disclosure, and validation rejects model output containing `#publi`, so it can't appear twice.

## Left to the builder

The exact prompt wording (iterated in the comparison), sample products for it, scoring weights, UI layout details, and retry and timeout tuning.
