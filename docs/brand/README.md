---
title: Grabby brand guide
description: Who Grabby is, the claw logo and its files, colours, type, voice, and where Grabby's brand shows (and where the affiliate's does).
tags: [brand, logo, identity, voice, social, grabby]
last_verified: 2026-12-05
confidence: high
sources:
  - docs/08-voice-and-tone.md
  - docs/09-platform-voice.md
  - docs/15-platform-apps.md
---

# Grabby brand guide

**Grabby** is a platform for marketplace affiliates: Shopee today, with others such as Mercado Livre possibly later. It finds deals in every Shopee category and writes the posts. After the affiliate approves each one, it publishes it with their own affiliate link to Telegram, Pinterest, Instagram, Facebook, Threads, TikTok and YouTube. Every affiliate also gets a linktree-style achadinhos page to send their followers to. The handle is **@grabbybr**, and on connected platforms the app is registered as **Grabby App**.

![Final identity](board/slide-03.png)

## 1. Platform

| | |
|---|---|
| **Promise** | *A gente garimpa, você publica.* Grabby finds the deals and writes the posts; the affiliate approves them and earns. |
| **Audience** | Brazilian affiliates in every niche, of every gender, from side hustle to full time. They are mobile-first and want more good posts with less work, without risking their accounts. |
| **Personality** | Esperto (savvy) · prático · confiável · rápido · bem-humorado, without forcing it. |
| **What it is not** | A get-rich promise, spammy, or anything that looks official from Shopee or Mercado Livre. "Grabby" means quick hands that grab the good deal, not greed. |

## 2. The logo

**Idea:** a claw-machine claw closing on the prize: *pegou!* The claw is Grabby grabbing the deal for you, and the ball is the deal. The opening is narrower than the ball, so the prize never falls out.

| Version | File | Use it for |
|---|---|---|
| Horizontal (primary) | `logo/grabby-horizontal.svg` | The hub, banners, video end cards, headers |
| Stacked | `logo/grabby-stacked.svg` | Square spaces, story covers, merch |
| Symbol | `logo/grabby-symbol.svg` | Small spaces, stickers, watermarks on Grabby's own content |
| Symbol, small cut | `logo/grabby-symbol-small.svg` | Anything 32 px or smaller (thicker ring, bigger ball) |
| Wordmark | `logo/grabby-wordmark.svg` | Where the claw already appears nearby (e.g. the hub sidebar) |
| **Social avatar** | `social/grabby-avatar-1080.png` (`logo/grabby-avatar.svg`) | **The profile picture on every @grabbybr profile** |
| Avatar preview (circle) | `logo/grabby-avatar-circle.svg` | Mockups and previews; upload the square PNG instead |
| App icon / favicon | `logo/grabby-app-icon.svg`, `web/` | The hub's tab and home-screen icon |

Each version has these colour variants:

- **Default:** ink claw and berry ball, for light backgrounds.
- **`-reversed`:** white claw and yellow ball, for ink backgrounds. The ring is thinned by 2 units to offset the glow of light-on-dark.
- **`-black` and `-white`:** one colour, for single-colour printing, Telegram stickers and watermarks.

The wordmark is custom lettering built from one round bowl and one stem width. **Never retype "grabby" in a font**; use the files.

### Clear space and minimum size

- **Clear space:** keep a gap equal to the **diameter of the ball** on every side. It scales with the logo.
- **Minimum sizes:**
  - Horizontal: **80 px wide** on screen, 25 mm in print.
  - Symbol: **16 px**, using the small cut for anything ≤ 32 px.
  - Avatar: tested and readable down to **24 px** in a circle crop.

### Don'ts

- Don't stretch, rotate or recolour the logo outside the palette.
- Don't add shadows, outlines or gradients.
- Don't move the ball out of the claw or swap the order of the parts.
- Don't put the berry ball on ink: the contrast is only 2.8:1. Use the `-reversed` file instead.
- Don't put the logo on a yellow field: yellow and navy are Mercado Livre's colours. Yellow is the ball, never the background.
- Don't place the logo on a busy photo without a solid ink container.
- Don't pair the logo with a marketplace's logo or colours in a way that suggests an official partnership.

## 3. Colour

Ink leads, yellow is the signature, and berry is the accent. Grabby serves affiliates in every niche, so its first impression (avatar, app icon, favicon) is the dark ink tile with the yellow prize, which is neutral and still distinctive.

| Name | Role | HEX | RGB | CMYK (approx.) |
|---|---|---|---|---|
| **Tinta** | Lead: avatar and app-icon tile, text, dark surfaces | `#1E1033` | 30 16 51 | 41 69 0 80 |
| **Prêmio** | Signature: the ball on ink, the price tag in the hub | `#FFC93C` | 255 201 60 | 0 21 76 0 |
| **Framboesa** | Accent: buttons and links in the hub, the ball on light backgrounds | `#B5176F` | 181 23 111 | 0 87 39 29 |
| **Branco** | Backgrounds, reversed claw | `#FFFFFF` | 255 255 255 | 0 0 0 0 |

The CMYK values are straight conversions. Have a printer proof them, and pick a Pantone from a physical swatch book before any spot-colour job.

**Why these colours:** the space around Grabby is full of Shopee orange (`#EE4D2D`), Pinterest red, Mercado Livre's yellow and navy, and Nubank purple. Grabby's near-black aubergine with a small golden ball, plus a berry accent, sits away from all of them.

**Contrast (WCAG):**

| Pair | Ratio | Use |
|---|---|---|
| Tinta on white | 17.8:1 | Text OK |
| Prêmio on Tinta | 11.6:1 | Text OK |
| White on Framboesa | 6.3:1 | Text OK |
| Prêmio on Framboesa | 4.1:1 | Large text and graphics only |
| Framboesa on Tinta | 2.8:1 | Avoid |

The hub's light and dark themes (`frontend/src/index.css`) and the link and legal pages (`backend/app/services/bio_assets/bio.css`) use these colours, with lighter tints for dark mode.

## 4. Type

- **Bricolage Grotesque** for headlines, thumbnail text and kickers. Bold 700 or ExtraBold 800.
- **Figtree** for body text and captions inside graphics. Regular 400 or SemiBold 600.
- Both are SIL Open Font License (Google Fonts) and are already used in the hub and the link page.
- Web fallback: `system-ui, sans-serif`.

## 5. Voice

Grabby has two voices. Keep them apart.

**Grabby speaking to affiliates** (the hub, @grabbybr posts, e-mails, help text):

- **"Você", direct and practical:** plain verbs, sentence case, one job per sentence. "Conecte o Telegram", not "Integração de canais".
- **Honest about money:** show real commissions and real limits. Never promise earnings ("ganhe R$ 5 mil por mês") or imply Shopee endorses Grabby.
- **Respect the affiliate's control:** nothing is published without their approval, and the copy says so.
- **Light humour, rarely:** a *pegou!* when a post goes out, never in errors. Errors say what went wrong and how to fix it.

**What Grabby writes in each affiliate's posts** is the affiliate's voice, under the affiliate's name, never Grabby's. It's the curator who picked this for you ("separei", "achei"), with honest urgency and a visible #publi. The research is in [08-voice-and-tone.md](../08-voice-and-tone.md), and the per-network rules are in [09-platform-voice.md](../09-platform-voice.md).

**@grabbybr profile bio** (fits Instagram's 150 characters):

> Pra afiliados da Shopee 🧲
> Ache ofertas em todas as categorias e publique com o seu link em 7 redes.
> Sua página de achadinhos incluída.

## 6. Where Grabby's brand shows

| Surface | Whose brand | What to use |
|---|---|---|
| The hub | Grabby | Claw tile and wordmark in the sidebar and sign-in screen; tab and home-screen icon from `web/` |
| Privacy policy and terms | Grabby, by name | The text names Grabby and "Grabby App". The header shows the affiliate's page name, since visitors reach these pages from it. |
| Each affiliate's link page | **The affiliate** | Their title and monogram (the yellow tag with their initial), in the Grabby palette. No Grabby logo. |
| Posts published for affiliates | **The affiliate** | Their copy, link and #publi. Grabby never appears. |
| @grabbybr profiles | Grabby | `social/grabby-avatar-1080.png` as the profile picture; banners from `social/grabby-horizontal-1200.png` or the reversed version on Tinta |
| @grabbybr videos | Grabby | `-reversed` horizontal lockup on Tinta for the end card |

**Ideas for growing the system:**
- **Motion:** for a 1.5 s end card or the hub's "published" moment, the claw drops, closes on the ball and lifts.
- **Pattern:** the ball becomes a dot pattern in Prêmio on Tinta, for covers and stories.
- **Link page:** an optional, discreet "feito com Grabby" footer, only if affiliates opt in. Not built.

![In use](board/slide-04.png)

## 7. Files and rebuilding

- `logo/`: SVG masters, all filled paths with no live text.
- `web/`: favicon set, icons, `site.webmanifest`, `head-snippet.html`. Copies live in `frontend/public/`.
- `social/`: PNGs ready to upload.
- `board/`: the presentation slides.
- `source/`: the generators. Rebuild the masters with `python docs/brand/source/final.py docs/brand/logo`.

## 8. Open items

- **Trademark:** no Brazilian "Grabby" brand turned up in a web search, but that isn't clearance. Run an **INPI** search for GRABBY before printing anything, in the classes a trademark agent or lawyer confirms (advertising, online content, and software, since the hub carries the name). Some US marks use the name (a dead carrying-handle mark, a wall anchor, and a 2021 software/marketplace filing whose owner wasn't visible).
- **Search neighbours:** the **Grabby Awards** (the "Grabbys") are a Chicago award for gay adult video, run by GRAB Magazine. Searches for the bare name can surface adult content. Always use the full handle **@grabbybr**, and don't use #grabby as a hashtag.
- **Name similarity:** Grab, the superapp, is a different market and colour (green), but keep Grabby away from green.
- **Handles:** confirm that @grabbybr is free on every platform before announcing.
- **Platform app names:** the policy says the app appears as **Grabby App** on connected platforms. Rename the app from "FID Achadinhos Hub" to "Grabby App" in the Pinterest, TikTok, Meta and Google consoles so the policy stays true ([15-platform-apps.md](../15-platform-apps.md)).
