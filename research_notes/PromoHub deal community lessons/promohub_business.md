# PromoHub as a business: public research notes

Checked 2026-12-03. Read-only. Scope: Brazil, 2023 to Dec 2026. Sources are marked CONFIRMED (seen in a fetched page or search result) or INFERRED.

Tool limits, stated up front: web.archive.org could not be fetched by the research tool (refused). The built-in browser pane is not approved for promohub.com.br, so I could not read its rendered footer. Several promohub.com.br sub-pages (/termos-de-uso, /sobre) returned HTTP 404. Search returned no PromoHub-specific hits for any channel, press, or company record. The primary-source file (`site_and_api_primary.md`, same folder) is the only source for the site's activity, feed, and affiliate data.

## Who runs it (company, publicly presented)

### Takeaway
No legal entity, CNPJ, founder, or address is publicly attached to PromoHub in anything I could reach. The only public self-description is the slogan and an affiliate-commission disclosure.

### Cited Findings
- Title and slogan: "PromoHub - A melhor comunidade de promoções do Brasil!" CONFIRMED on https://promohub.com.br/ (page title, via WebFetch on the live site, 2026-12-03).
- Affiliate disclosure in the footer: "Quando você compra por meio de links em nosso site podemos ganhar uma comissão de afiliados sem nenhum custo para você." CONFIRMED on https://promohub.com.br/ (WebFetch, 2026-12-03). Also recorded in `site_and_api_primary.md`.
- No company name, CNPJ, address, "Sobre", "Contato", or "Anuncie" text was present in the fetched home page content. The fetch returned only a partial page. CONFIRMED absent from what the tool returned; NOT a confirmed absence from the full site.
- https://promohub.com.br/termos-de-uso and https://promohub.com.br/sobre both returned HTTP 404 on 2026-12-03. Whether these pages existed in 2023 to 2025 is unknown.
- A CNPJ search for "promohub.com.br" returned only unrelated companies with similar "promo" names (e.g. PROMO INTELIGENCIA TURISTICA LTDA, PROMOVA CO PROMOCOES, BUILD-UP PROMOCAO DE VENDAS LTDA). None is linked to PromoHub. These are NOT matches; do not treat them as the operator. CONFIRMED result list, no link to PromoHub; e.g. PROMO INTELIGENCIA TURISTICA LTDA at https://monitorcnpj.com.br/cnpj/10460019000174/ (search result, 2026-12-03).

### Inferences
- The site is a deal feed plus WhatsApp group funnel that earns Amazon, Mercado Livre, Magalu, AliExpress, and Awin commissions. The affiliate disclosure is the only legal-style line visible. INFERRED from the disclosure and the offer data.
- A business this size would normally carry a CNPJ and a legal name in its Termos or footer. The missing Termos page (404) is consistent with it being gone or never published at that URL. INFERRED, not confirmed.

### Gaps
- Legal entity name, CNPJ, and founders: not found. The Termos and Sobre pages 404'd, the footer was not readable, and the Wayback Machine was not reachable through the tool.
- Reclame Aqui: search for "promohub" found no company profile. Only Promobit and Promo.com profiles came up (https://www.reclameaqui.com.br/empresa/promobit_189334/lista-reclamacoes and https://www.reclameaqui.com.br/empresa/promo-com/lista-reclamacoes/). This is a negative search result, not proof of absence.
- LinkedIn company page: not searched successfully; no result.

## Channels and audience size

### Takeaway
The channels are confirmed only from the site's own data: a WhatsApp group funnel (`join.promohub.com.br/geral`, `/baby`) and the offer feed. No follower or member count for any channel was found in public sources.

### Cited Findings
- Category-to-WhatsApp-group mapping and the join link: CONFIRMED from the site's own offer `formattedMessage` text, which links to `https://join.promohub.com.br/geral` (see `site_and_api_primary.md`, API sampled 2026-12-03).
- The group link now redirects to https://redirecionazap.com/r/promohub-geral, which reads "Campanha encerrada" and "Esta campanha foi encerrada e este link não leva mais a nenhum grupo." Also "Se você recebeu este convite, peça um link atualizado a quem compartilhou." CONFIRMED (WebFetch, 2026-12-03). The page shows no operator name, logo, footer, or group name.
- TikTok `@promohub_club`: the profile fetch returned only "Please wait..." with no name, bio, or counts. NOT CONFIRMED. Whether it is the same brand is unverified. The handle name is suggestive but not proof.
- Instagram, X, YouTube, Telegram: no PromoHub profile found in search. The Instagram search returned no PromoHub account. The Telegram search returned no PromoHub group (https://www.promobit.com.br/blog/melhores-grupos-de-telegram/ and similar are unrelated).
- WhatsApp Channel search for "PromoHub" returned only unrelated channels. No PromoHub Channel was found.

### Inferences
- Its audience reach was mainly through WhatsApp group forwarding: each offer message ends with a join-the-group link, so every forward recruits members. CONFIRMED that the template does this (site's `formattedMessage`); the scale is INFERRED.
- The site had about 91,700 live offers in the feed (917 pages x 100) and ids to 205,535 (CONFIRMED in `site_and_api_primary.md`). This describes activity volume, not audience size.

### Gaps
- Group member counts per period: not found anywhere public.
- Follower counts for TikTok, Instagram, X, YouTube, Telegram: not found (TikTok fetch failed; others not found).
- Whether the TikTok @promohub_club is the same brand: unverified.

## Timeline (dated)

### Takeaway
The verified timeline is from the site's own feed only: first offer 2023-01-19, category and store mix changed across 2023 to 2025, and the last offer 2025-06-11. No external dated event (launch, press, closure notice) was found.

### Cited Findings
- First offers 2023-01-19 (id 274); last offer 2025-06-11 (id 205535, PS5 Slim via AliExpress/Awin). CONFIRMED from the JSON feed (see `site_and_api_primary.md`, sampled 2026-12-03). The offer page is https://promohub.com.br/ofertas/205535.
- 2023 had 7 categories (each with its own Amazon tag); by 2024 to 2025, only `geral` and `baby` remained. CONFIRMED from sampled offer tags (`site_and_api_primary.md`). The tags are not personal data; no curator names are repeated here.
- Store mix: Amazon-only in Jan 2023; Amazon plus Magalu by Aug 2023; by Apr to Jun 2025, Mercado Livre about 50, Amazon about 45, plus AliExpress, KaBuM, Samsung. CONFIRMED from sampled pages (`site_and_api_primary.md`).

### Inferences
- The consolidation to two groups plus a shift to Mercado Livre suggests the operator pruned to what converted. INFERRED from the tag and store changes, not from any stated reason.

### Gaps
- Launch date of the brand or the domain: not found. The earliest offer in the feed is 2023-01-19, but the site may predate it.
- Any public announcement of closure or change: none found.

## Why it stopped in June 2025, and whether it continues

**Correction (2026-12-03, after this note was written):** PromoHub continues. The user's own WhatsApp shows the group "PromoHub - Ofertas #60" (admin-only) receiving forwarded Mercado Livre offers on 2026-12-03 at 22:25 and 22:29, with `meli.la` links and an "@promohub.br" logo on the images. Only the website feed and the `geral` redirect stopped. The inferences below about a wind-down are wrong, and are kept only as a record. See `site_and_api_primary.md`, "WhatsApp groups in December 2026".

### Takeaway
No public announcement, rebrand, merger, or new domain was found. Two facts are confirmed: the feed stops on 2025-06-11 and the main WhatsApp funnel now shows "Campanha encerrada". The reason is unknown.

### Cited Findings
- Newest live offer created 2025-06-11; every card says "há mais de 1 ano" (CONFIRMED, `site_and_api_primary.md`).
- Group link now shows "Campanha encerrada" (CONFIRMED, https://redirecionazap.com/r/promohub-geral, 2026-12-03).
- Search for PromoHub closure, encerramento, or comunicado in Portuguese found nothing relevant. Results were about Promobit, Passageiro de Primeira's grupos.promo, Easypromos (groups removed in 2022, unrelated), and PPV (ongoing). None mentions PromoHub. Search: "PromoHub" encerrou grupos promoções 2025 (2026-12-03).
- The redirect service's own help text describes what happens when a campaign ends: leads are sent to a closing URL, and a waitlist page can be shown (https://redirectmais.gitbook.io/central-de-ajuda/redirecionador-por-clique-atendimento-em-rodizio/como-criar-uma-campanha). This describes the Redirect+ product, not redirecionazap.com; the link between the two is INFERRED only.

### Inferences
- The stop is consistent with the operator closing the group funnel centrally (the redirect was closed, not the group links individually). INFERRED from the redirect text and the feed stopping on the same day-range, not from a statement.
- The feed stop and funnel closure may be a deliberate wind-down. Unverified.
- No evidence it continues under another name, domain, or channel was found in the sources I could reach. A WhatsApp Channel search returned no PromoHub channel. NOT FOUND.

### Gaps
- Reason for the stop: not found.
- Successor brand, domain, or channel: not found.

## The "-split" tags, clickrefs, and "GATUNO-SPLIT"

### Takeaway
"Gatuno" returned no matching deal community or site in search. The "-split" suffixes in 2025 tags and clickrefs are confirmed as present in the data; their meaning, including any partner arrangement, is unverified.

### Cited Findings
- 2025 Amazon tracking tag `geral-split-20` and offer-page clickref `PROMOHUB-SPLIT` are CONFIRMED in `site_and_api_primary.md` (sampled 2026-12-03). The home-feed clickref is `PROMOHUB`.
- One Samsung Awin link carries an inner clickref `GATUNO-SPLIT` under a different Awin affiliate id (903943 vs 1893804). CONFIRMED in `site_and_api_primary.md`.
- Search "Gatuno promoções ofertas grupo" returned no community, site, or group named Gatuno. The closest result was "Gatry" (a different name, not confirmed related). Results: https://www.escorregaopreco.com.br/ofertas/grupoa and https://www.promodescuentos.com/grupo are unrelated (2026-12-03).

### Inferences
- "-split" likely marks a revenue-split or tracking arrangement where a second party is credited, given the naming pattern across surfaces. INFERRED only; no source defines it.
- "GATUNO" is probably a partner label used inside a deal link, but there is no public evidence of a partnership or merger with PromoHub. INFERRED only.

### Gaps
- What "Gatuno" is: not found.
- Whether a partnership, split, or merger exists: not found. Do not treat the tag as proof.

## Bottom line for the report writer

- Confirmed: the site's branding, affiliate disclosure, feed dates (2023-01-19 to 2025-06-11), category and store changes, and the closed WhatsApp group funnel.
- Not found in any reachable public source: legal entity, CNPJ, founders, channel counts, press, Reclame Aqui profile, closure announcement, successor brand, or the meaning of "Gatuno".
- Tool limits that block a fuller answer: Wayback Machine refused; built-in browser not approved for the site; several site pages 404.
- Recommended next steps if the user wants more: approve the browser pane for promohub.com.br to read the rendered footer and Termos; provide a Wayback access route; ask the user whether they have the group's public invite history or any PromoHub notice they received.
