# Affiliate attribution and link mechanics (PromoHub and the four programs)

Research date: 2026-12-03. Read-only. No programs joined. Labels: [official] = program's own page, read in this session; [secondary] = third-party blog or vendor; [inferred] = my reading, not stated by the source; [unverified] = found only in one weak source or not checked.

Main limit: the Brazilian Amazon Operating Agreement and Program Policies, the Mercado Livre affiliate pages, and the Awin Brazil publisher terms could not be read in this session (403, 404, or unreadable PDF). Where the only official text read was the US Amazon site, that is said below.

## 1. What PromoHub did (from the primary note)

Source: `site_and_api_primary.md` in this folder (checked 2026-12-03). [official, observed on promohub.com.br]

- Amazon: one tracking tag per curator (2023), then per WhatsApp category, later one `geral-split-20`.
- Mercado Livre: links through the affiliate social profile `mercadolivre.com.br/social/promohub?matt_tool=82447353&...`.
- AliExpress and Samsung: Awin, with `clickref` = `PROMOHUB` (feed) vs `PROMOHUB-SPLIT` (offer page).
- Posts link to their own page `promohub.com.br/ofertas/<id>` (coupon with a copy button, "price may change" notice), not the raw affiliate link.
- Group links go through a link rotator (redirecionazap.com).
- The website feed stopped in June 2025, and the `geral` join link is closed. The WhatsApp groups still post as of 2026-12-03 (user's screenshot), now with `meli.la` links straight to Mercado Livre and no offer page in between. Outcome is not evidence either way about the tactics.

## 2. Amazon Associados Brasil

Caveat: the Brazil pages below returned 404 (`associados.amazon.com.br/help/operating-agreement`). The rules here come from the US Associates site (`affiliate-program.amazon.com`), which is the same Operating Agreement family but not the Brazil text. Confirm each clause on `associados.amazon.com.br/help/operating/policies/` before relying on it.

Brazil help index (read): Contrato Operacional at `https://associados.amazon.com.br/help/operating/agreement/` and Políticas do Programa at `https://associados.amazon.com.br/help/operating/policies/`. [official, index only; text not read]

### Tracking IDs and reporting
- Special Links "must use the Associates ID we have assigned to you" (Participation Requirements §2(a)). Sub-tags: "we may issue you additional 'sub-tag' Associate IDs" (§2(b)), i.e. on request and with approval. [official, US: https://affiliate-program.amazon.com/help/operating/policies, updated 2026-04-14]
- Number of tags allowed in Brazil: not found. [gap]
- Per-tag reporting in Brazil: the reports page exists (`https://associados.amazon.com.br/home/reports`), but its text was not read. [gap]
- Commission Income Statement §5 (US): "Associates' tags should only be used to benefit from Amazon Associates commissions." [official, US]

### (a) WhatsApp, Telegram, email
- Special Links may be used only "via emails, SMS messages, or social media posts", and only to recipients who "have opted-in" and get an "easy way to opt out". [official: https://affiliate-program.amazon.com/help/node/topic/GQ5CMSPVXBXSFDFV]
- Brazil is in the page's country list (22 countries). [official, same URL]
- The Participation Requirements §4 (US) bar offline use of promotional activity. [official, US policies page]
- WhatsApp is not named. Reading: a WhatsApp group is a social/messaging post sent to people who did not opt in to your list, so it likely fails the opt-in test. [inferred; a WhatsApp group that members joined is closer to a solicited channel, but the text does not say so]
- Blogs disagree on whether WhatsApp links are fine (DivulgaNinja says yes, another blog says no). [secondary, conflicting]

### (b) Redirects, interstitials, cloaking, shorteners
- Commission Income Statement §2(e) (US): no commission on a purchase referred "through a link that sends users indirectly to an Amazon Site via an intermediate site." [official, US]
  This is the most important finding for PromoHub's `/ofertas/<id>` page: if an Amazon link goes through an intermediate page, the sale can be excluded. [inferred for the Brazil program; check the Brazil Income Statement]
- Participation Requirements §6(v): no "cloak, hide, spoof, or otherwise obscure the URL of your Site." [official, US]
- §6(w): links may not make "it unclear that you are linking to an Amazon Site." [official, US]
- §6(j): no "modify, redirect, suppress, or substitute the operation of any button, link." [official, US]
- Help topic on automatic redirects exists (`https://associados.amazon.com.br/help/node/topic/GVFBVT6N73NTC933`); its answer was not read. [gap]
- Shorteners: the rule is "clear it is an Amazon link". A third-party shortener is not clearly banned, but a generic shortener would fail the "clear" test. [inferred]

### (c) Price display and freshness
- Price disclaimer required: "Product prices and availability are accurate as of the date/time indicated." It must sit next to the price, or be linked. [official, US IP License §2(i): https://affiliate-program.amazon.com/help/operating/policies]
- Date/time stamp next to displayed prices. [official, US, same]
- Prices may be shown only if Amazon serves the link or you use the APIs (Participation Requirements §2(b)). [official, US]
- No price tracking or price alerts on your site (§6(y)). [official, US]
- Associates must not make "inaccurate, overbroad, deceptive or otherwise misleading claims" about products or prices. [official, US, Amazon Partner Network page for offline/guidelines]

### (d) Splitting or sharing commissions
- No explicit clause on splitting found. Closest rules: tags only to benefit the Associate (Income Statement §5), and no diverting commission from a participating site (Participation Requirements §6(r)). [official, US]
- Reading for PromoHub's `-split` tags: a split that passes a commission to another party is likely a diversion risk. [inferred; the PromoHub note says the meaning is unverified]

## 3. Mercado Livre Programa de Afiliados e Criadores

Caveat: `mercadolivre.com.br/afiliados` returned 403, and `mercadolivre.com.br/l/afiliados-home` returned 403. No official rule text was read. Everything below is from search snippets and blogs.

- "Perfil social" / `/social/<name>`: a public affiliate profile page on ML where links are generated. Found only as a feature name in Hotmart's blog (Ganhos EXTRAS, cupons, listas, Perfil Social). [secondary: https://hotmart.com/pt-br/blog/afiliado-mercado-livre]. Exact behaviour not checked. [unverified]
- `matt_tool=82447353`: a parameter that identifies the affiliate account (`matt_tool` is the affiliate ID param). Meaning is inferred from the URL shape. [inferred, unverified]
- `ref=`: a tracking label; ML lets affiliates add labels to links (docs/02 says so). [official per existing docs; not re-read]
- Commissions: "up to 16%, depending on category." [secondary, Exame, Feb 2026: https://exame.com/revista-exame/boca-a-boca/]
- Attribution window: purchase within 24 hours of the click. [secondary, Hotmart: https://hotmart.com/pt-br/blog/afiliado-mercado-livre]
- Eligibility: active ML Brasil account, not an ML seller. ML reviews each profile; approval is not automatic. [secondary, Canaltech and DivulgaNinja, 2026. Canaltech: https://canaltech.com.br/internet/mercado-livre-lanca-programa-de-afiliados-para-criadores-de-conteudo-261989/]
- Creator tier: more than 10,000 followers on TikTok or Instagram. Already in docs/02 as a snippet; not re-checked. [official snippet per docs, unverified]
- WhatsApp: a blog (Tactus) says WhatsApp groups, broadcast lists and direct contacts are permitted channels. [secondary, unverified: https://tactus.com.br/como-vender-como-afiliado-no-mercado-livre/amp/]
- Prohibited: search-engine promotion, paid search ads, buying through your own link, fraud. Account can be cancelled. [secondary, Tactus, same source]
- Redirect or coupon pages: not found in any source read. [gap]
- Links to home, offers, search and category pages cannot be created (docs/02, from official text). [official per existing docs]

## 4. Awin Brazil (AliExpress, Samsung, others)

Caveat: the Awin Brazil publisher terms PDF (`awin.com/docs.awin.com/Legal/Publisher+Terms/2025/BR_EN-(US)-Awin-Brazil-Publisher-terms-August-2025.pdf`) came back as binary the tool could not read. The clauses below are not verified.

- Advertisers (Awin merchant profiles, from search snippets): AliExpress Brazil (`ui.awin.com/merchant-profile/18879`), Samsung Brasil (`ui.awin.com/merchant-profile/25539`). KaBuM and others were named in PromoHub's history, not checked here. [official profile pages, read via search snippet only]
- AliExpress Brazil attribution window: 30 days (Awin profile snippet). [official snippet, not re-read]
- Samsung Brasil: 1-day last-click window; coupons, social, deal forums, blogs and cashback allowed; individual affiliates (pessoa física) not accepted. [official profile snippet, not re-read; verify before applying]
- `clickref`: Awin's Brazil sub-network best practice says the first clickref field should carry the sub-publisher ID. [official: https://www.awin.com/docs.awin.com/marketing/Brazil/Sub-network+best+practices.pdf, title only in search, not read]. Awin clickref is a free-form field for sub-tracking per link, which is how PromoHub used `PROMOHUB` vs `PROMOHUB-SPLIT`. [inferred from the PromoHub note]
- Publisher approval and payment threshold: not verified. [gap]
- Note: a Samsung listing says publishers outside Brazil bear import and wire costs; this matters only if the hub is not Brazilian. [secondary, not verified]

## 5. Shopee Brasil (comparison)

Checked against `research_notes/Affiliate automation tools benchmark/shopee_br_rules.md`. Nothing new was found that changes it. Additions from this session:

- Sub-ID slots: 5 (already in docs/07, [official]). Returned joined with `-`.
- WhatsApp and Telegram: not mentioned in the official text as read. Still open. [official, not contradicted]
- Redirect pages: §4.5 bans auto-redirects "sem ação do Usuário" and cookie stuffing. A click-through interstitial the user chooses is therefore not clearly banned. [official per shopee_br_rules.md]
- Interstitials with coupon copy: not addressed in the text. [gap]
- Ads with Shopee links: banned by §4.4(o), with the boosted-post conflict in §13.3 (unresolved). [official per shopee_br_rules.md]
- §4.3(d): content must not carry links to other e-commerce platforms. Conservative reading: no ML or Amazon links in the same content as a Shopee link. [official, scope unclear]

## 6. Interstitial and landing pages: summary

| Program | Allowed? | Basis |
|---|---|---|
| Amazon BR | Not clearly. Excluded commission if the purchase comes through an intermediate site (US text). Cloaking banned. The page must make it clear the link goes to Amazon. | [official, US §2(e), §6(v), §6(w)] |
| Mercado Livre | Unknown. | [gap] |
| Shopee BR | Click-through is not clearly banned. Auto-redirects are banned. | [official, §4.5] |
| Awin (AliExpress, Samsung) | Unknown; Awin's terms not read. | [gap] |

Conversion evidence (copy coupon before leaving, link-rot repair, disclosure): no reliable study found in this session. [gap] PromoHub's own use of the page (with a `PROMOHUB` vs `PROMOHUB-SPLIT` split) is the only evidence, and it is a measurement design, not a result. Their feed stopped in June 2025, so there is no outcome data.

## 7. What it would take to match PromoHub on the Amazon and Awin parts (our product)

1. Amazon: do not route Amazon links through our own page before the purchase, unless the Brazil Operating Agreement says otherwise. Show the price-date disclaimer next to every price. Ask Amazon affiliate support whether WhatsApp groups count as Special Link channels, and whether sub-tags are allowed in Brazil.
2. Mercado Livre: check the official text on `mercadolivre.com.br/afiliados` in the logged-in portal before any WhatsApp posting. The `/social/` link format and `matt_tool` are not documented in any source I could read.
3. Awin: read the Brazil publisher terms in a browser (the PDF did not parse), then apply only for the programs whose "allowed channel" matches WhatsApp.
4. Shopee: the existing rule set stands. Add a check that the same content does not carry an ML or Amazon link (§4.3(d)).

## Gaps (summary)

- Brazil Amazon Operating Agreement and Program Policies text (404 and US-only read).
- Amazon BR tracking-ID limit and per-ID reporting.
- Mercado Livre official affiliate pages (403); matt_tool, `/social/` behaviour, WhatsApp rule.
- Awin Brazil publisher terms (unreadable PDF); payment threshold; clickref limits.
- Any evidence on conversion effects of interstitials.
- Splitting or revenue-share rules in all four programs (none found in what was read).
