---
title: LLM model comparison for post copy
description: Which OpenRouter models write the hub's post copy best (free and paid), how they were tested on real Shopee products, and why the default pools are what they are.
tags: [llm, openrouter, models, evaluation, copywriting]
last_verified: 2026-12-01
confidence: medium
sources:
  - backend/scripts/eval_llm.py
  - backend/scripts/eval_products.json
  - https://openrouter.ai/docs/api-reference/limits
  - https://openrouter.ai/api/v1/models
---

# LLM model comparison for post copy

## Result: default pools

| Order | Free pool | Paid pool (only when every free model fails) |
|---|---|---|
| 1 | `baidu/ernie-5.5-flash-preview:free` | `qwen/qwen3.7-flash` |
| 2 | `nvidia/nemotron-3.5-super-vl:free` | `google/gemma-4-26b-a4b-it` |
| 3 | `google/gemma-4-31b-it:free` | `google/gemma-4-31b-it` |

The prompt is **v2**: the rules plus one worked example. These are code defaults (`app/llm/brief.py`, `DEFAULT_POOLS`) and can be changed any time in **Ajustes → Modelos de IA**.

## Method

- **Products:** 8 real Shopee Brasil listings collected on 2026-12-01: 5 kitchen and drawer organizers, 2 hair dryer brushes and 1 pet bed. They include messy seller titles ("Armazenamento De Cozinha Rack De Toalhas…", an ALL-CAPS "CAMA PET DONUT NUVEM PELUCIA…").
- **Prompts:**
  - v1: rules only.
  - v2: rules plus one worked example for a product outside the set.
- **Scoring in code (`app/llm/validate.py`):**
  - valid JSON with the four styles, within length and hashtag limits
  - no `R$`, `%`, links, "frete grátis", "cupom", `#publi`
  - none of the banned AI-sounding phrases
- **Human read** of pt-BR naturalness on the hardest products: the messy rack title and the shouting pet-bed title.
- **Where it ran:** on the VPS (the API key never left the server), in three passes on 2026-12-01.

## Results

### Paid (pass 2 and 3, prompt v2)

| Model | Valid | Median speed | Cost per post | Notes |
|---|---|---|---|---|
| `qwen/qwen3.7-flash` | 8/8 | ~4.9 s | ~US$ 0.00006 | Cheapest. Natural ("Quem nunca teve aquele cheiro ruim na pia…"). Sometimes invented a number ("pronto em 5 minutos"), so the brief now forbids invented numbers. |
| `google/gemma-4-26b-a4b-it` | 16/16 (v1+v2) | ~2.1 s | ~US$ 0.00015 | Fastest. Good, slightly more generic. |
| `google/gemma-4-31b-it` | 16/16 (v1+v2) | ~3.1 s | ~US$ 0.0003 | Most reliable ("Ninguém merece aquela poça de água embaixo da esponja da pia, né?"). |
| `deepseek/deepseek-v4.1-flash` | 8/8 (v2), 12/16 overall | ~4–7 s | ~US$ 0.0003–0.0005 | The most human-sounding, but pricier and less consistent across runs. |
| `mistralai/mistral-small-24b-instruct-2501` | 8/8 | ~32 s | ~US$ 0.00009 | Too slow for the regenerate button. |

### Free (prompt v2, pacing within 20 req/min)

| Model | Valid | Median speed | Notes |
|---|---|---|---|
| `baidu/ernie-5.5-flash-preview:free` | 7/7 judged | ~2.5 s | Very natural ("Sabe aquela esponja que vive boiando na pia?"). A "preview" model, so it may disappear: the chain falls through. |
| `nvidia/nemotron-3.5-super-vl:free` | 8/8 | ~3.4 s | Natural ("Esponja secando em pé, toalha pendurada e a bancada livre."). |
| `google/gemma-4-31b-it:free` | not judged | — | Its providers rate-limited 100% of calls on the day. Its paid twin was flawless, so it's kept as the last free fallback. |
| `google/gemma-4-26b-a4b-it:free` | not judged | — | Same provider saturation. |
| `recursive/flint-v1.0:free` | 8/8 | **~79 s** | Too slow. Reasoning can't be turned off. |
| `particle-ai/particle-1:free` | 0/8 | — | "This model is unavailable for free" (moved to paid). |

### Prompt

v2 beat v1 for every model that ran both: more valid answers, and faster (for example Gemma 26B ~7.8 s → ~2.1 s). The worked example anchors the format and tone.

## What the comparison changed in the code

1. **Thinking models returned empty answers.** Qwen, Nemotron and Flint spent the whole 1,500-token budget on hidden reasoning. The client now sends `reasoning: {enabled: false}` and `max_tokens: 4000`, and falls back to `{effort: low, exclude: true}` when a model requires reasoning.
2. **A wrong-shaped answer crashed validation.** A model returned a section as plain text instead of an object. `check()` now rejects it instead of raising (this would also have crashed the daily draft job).
3. **Rate limits.** Per OpenRouter's docs, free models allow 20 requests/minute, and 1,000/day for accounts that have bought credits. Paid models have no request cap. 429s carry `Retry-After` (seconds) or `X-RateLimit-Reset` (epoch ms). The hub:
   - paces free calls ≥ 3.1 s apart
   - rests a rate-limited model until the hinted time (60 s if there's no hint)
   - switches the regenerate button to Pago while no free model is available

## Re-run it

```bash
OPENROUTER_API_KEY=... python -m scripts.eval_llm --models a:free,b:free --variants v2 --out report.json
```

The free model list on OpenRouter changes often. Re-run when a pool model starts failing in **Ajustes → Últimas chamadas**.

## Brief v3: one call or one call per platform (Dec 2026)

Brief v3 gives each platform its own voice ([09-platform-voice.md](09-platform-voice.md)). We tested whether a model writes those voices better with one call per platform (`--modes split`, 4 calls) than with all four in one call (`--modes one`), on the same real Shopee products.

| Model | Mode | Valid | Curator voice | Median latency | Cost (8 products) |
|---|---|---|---|---|---|
| qwen/qwen3.7-flash | one | 8/8 | 8/8 | 4.5 s | $0.0005 |
| qwen/qwen3.7-flash | split | 7/8 (1 false positive, since fixed) | 8/8 | 8.5 s | $0.0013 |
| google/gemma-4-26b-a4b-it | one | 8/8 | 8/8 | 1.7 s | $0.0017 |
| google/gemma-4-26b-a4b-it | split | 8/8 | 7/8 | 3.7 s | $0.0028 |
| nvidia/nemotron-3.5-super-vl:free | one | 8/8 | 8/8 | 3.5 s | free |
| nvidia/nemotron-3.5-super-vl:free | split | 7/8 | 8/8 | 4.7 s | free |
| baidu/ernie-5.5-flash-preview:free (4 products) | one | 1/4 (2 rate-limited, 1 long first sentence) | 2/4 | 2.1 s | free |
| baidu/ernie-5.5-flash-preview:free (4 products) | split | 3/4 (1 rate-limited) | 3/4 | 5.8 s | free |

Reading the outputs side by side, both modes kept the voices apart: Pinterest stayed descriptive, Instagram stayed warm and first-person, video led with search words. **Decision: one call.** Splitting cost 1.6–2.5× more, took about 2× longer and made 4× the requests, with no quality gain. The only exception was ERNIE, whose results are mostly rate limits.

Both modes showed two faults, now addressed in the brief: assuming a female reader ("Cansada de…?") and beauty results promises ("cabelo de salão").

**Free models are off by default (Dec 2026).** Paid spend covers the month, so the paid pool writes every draft. Free models can be turned back on in "Modelos de IA".
