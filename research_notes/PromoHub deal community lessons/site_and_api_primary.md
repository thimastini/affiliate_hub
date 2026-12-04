# PromoHub: what the site and its public API show (primary source)

Checked 2026-12-03 in a browser, read-only. Sources: https://promohub.com.br/ , its JSON feed
`https://promohub.com.br/api/offers?page=N&perPage=100&sortBy=createdAt&filter=status::ne::false`
(the site's own front end calls it), https://promohub.com.br/ofertas/205535 , https://join.promohub.com.br/geral .

## What it is

- Title: "PromoHub - A melhor comunidade de promoções do Brasil!" A deal feed site plus WhatsApp groups.
  Not a SaaS tool: a curated promo community that earns affiliate commission.
- Footer disclosure: "Quando você compra por meio de links em nosso site podemos ganhar uma comissão de afiliados sem nenhum custo para você."
- Stack: Nuxt 3 front end (`/_nuxt/`), JSON API at `/api/offers`, images on CloudFront (`d10aktedg4flw1.cloudfront.net`, ULID file names), Cloudflare, Google Analytics (G-QT39WE9XZR).

## Status: the website feed stopped in June 2025, the WhatsApp groups did not

- Newest live offer: id 205535, created 2025-06-11 (PS5 Slim via AliExpress/Awin). Every card says "há mais de 1 ano".
- `join.promohub.com.br/geral` redirects to `https://redirecionazap.com/r/promohub-geral`, which now shows
  "Campanha encerrada ... este link não leva mais a nenhum grupo". That one join link is closed.

## WhatsApp groups in December 2026 (user's screenshot, 2026-12-03)

Source: a screenshot of the user's own WhatsApp, not something checked in a browser. Two posts.

- Group name "PromoHub - Ofertas #60". Only admins can send. Posts come from an admin account and are marked
  "Forwarded", which suggests each post is forwarded to every numbered group.
- Times: 22:25 and 22:29 on 2026-12-03.
- Format (both posts):
  ```
  [photo with "@promohub.br" logo, bottom right]
  1 PRA CADA DIA DE PRAIA            <- caps hook header
  *4 Short Tactel Masculino ...*     <- bold title
  De R$ 99 por *R$ 55* no Pix        <- old price, new price in bold, payment note
  https://meli.la/...                <- short link straight to Mercado Livre
  ```
  The second post: "MODELO DA ARAMIS DIFERENCIADO", "De R$ 379 por R$ 199 em 6x".
- Gone compared with the 2023-2025 `formattedMessage`: the link to `promohub.com.br/ofertas/<id>`, the join
  link, the coupon line, the 🔥/🚚/🛒/📲 emojis and the `~strikethrough~` (the old price is plain text now).
- `meli.la`: looks like Mercado Livre's own short link. A search found no source that names the domain. Unverified.

## How people join now (checked 2026-12-03, URLs from the user)

Read in the browser and with `curl` (headers and HTML only). Nothing joined.

- **Landing page** `https://geral-lp.promohub.com.br/` (title "Grupo de promoções"): one screen with "🎯 MELHORES
  PROMOÇÕES E CUPONS DIRETO NO SEU WHATSAPP", "🚨 GRUPO VIP 🚨", "100% GRATUITO", "OFERTAS com 50% 60% 70% OFF 🔥",
  one button "QUERO PARTICIPAR" (to `http://linktr.it/pgeral`) and "⚡️ JÁ SOMOS +180 MIL MEMBROS ⚡️". Meta
  description: "Receba cupons e ofertas de até 70% de desconto no WhatsApp".
  - It loads a Meta Pixel (id 951743425516626) that fires only `PageView`, with no event on the button. The name "lp"
    and the pixel suggest traffic from Meta ads, but no ad was seen. [inferred]
  - React build. Two dev paths (`/src/main.jsx`, `/src/styles/global.css`) fail to load; the page works anyway.
  - The "+180 mil membros" and "50-70% OFF" are their own claims. Their feed's median discount was 23%.
- **Linktree** `https://linktr.ee/promohub.geral`: "PROMOHUB OFERTAS", "A melhores ofertas no WhatsApp 👇🏻", one link
  "GRUPO DE PROMOÇÕES" to `http://linktree.promohub.com.br/pgeral`. Probably the Instagram bio link (@promohub.br on
  the images). [inferred]
- **The join page** behind both buttons: `linktree.promohub.com.br/pgeral` and `linktr.it/pgeral` return the same
  HTML (Cloudflare, HTTP 200). It is a script, not a redirect:
  - Android: `intent://chat?code=<invite>#Intent;scheme=whatsapp;package=com.whatsapp;S.browser_fallback_url=...`
  - other phones: `whatsapp://chat?code=<invite>`, retried at 0, 250 and 700 ms, then every 1.5 s;
  - then falls back to `https://chat.whatsapp.com/<invite>` after 1.1 s inside the Instagram or Facebook in-app
    browser, 2 s on iOS, 1.4 s elsewhere.
  So a tap inside Instagram opens the WhatsApp app directly instead of a web invite page. The invite code is
  written into the page, so rotation to the next group happens on their server. [inferred]
  `linktr.it` is not Linktree's domain (`linktr.ee`). It serves the same page as their own subdomain, so it is
  probably their tool or a white-label service. [inferred]
- **Group being filled now:** the invite opens "Pegar Promo #622". The group the user is in is "PromoHub - Ofertas
  #60". So there are at least two numbered series, and the numbers reach the hundreds. 622 full groups would hold
  far more than 180,000 people, so many groups are not full, or the numbers skip. [inferred]
- **Old join link chain:** `join.promohub.com.br/geral` -> 302 `app.gruposinteligentes.com/r/promohub-geral` -> 302
  `redirecionazap.com/r/promohub-geral` ("Campanha encerrada"). So they used Grupos Inteligentes, a group-management
  service, and then moved to their own join page.

## Scale

- Pagination: 917 pages x 100 = about 91,700 live offers (status not false). Offer ids reach 205,535, so about
  205k offers were created in total (the rest are hidden/expired).
- First offers: 2023-01-19 (id 274). Last: 2025-06-11. About 2.4 years.
- Id growth Apr 25 to Jun 11 2025: 203,296 to 205,535, about 2,240 ids in 47 days, roughly 48 offers created per day.
  The live feed in that window holds only about 200, so most created offers end hidden (status false), probably
  expired or deduped. Treat "48/day created" as an upper bound on posting volume.

## The offer record (one row of /api/offers)

Fields: `id, title, header, description, category, store, price, priceBasis (old price), parcels (installments),
coupon, freeShipping, url (affiliate link), tag (Amazon tracking id), direct (true/false), status, createdAt (unix),
imagePath, imagePathWithLogo (a second, branded PNG with their logo), formattedMessage, fromNow`.

`formattedMessage` is the ready-to-paste WhatsApp text the system generates per offer, e.g.:

```
FONEZÃO DA BASIKE

*Headphone Basike Bluetooth com Cancelamento de Ruído Ativo ANC*

de ~179,99~
*por 152,99 🔥* em até 3x

🚚 Frete Grátis c/ Amazon PRIME

🛒 Link de compra:
https://promohub.com.br/ofertas/203296

📲 Link do grupo de ofertas:
https://join.promohub.com.br/geral
```

Pattern: optional hook header in caps -> bold title -> `de ~old~` struck through -> `*por NEW 🔥* em até Nx` ->
free-shipping line -> `🎁 Cupom: CODE` when there is one -> link to their own offer page (not the raw affiliate link)
-> link to join the group (so every forward recruits members).

## The hook headers (human editorial voice)

58 of 100 recent offers have a header. Examples: "WHEYZÃO NA TU RAL", "CORREEE Q É RELÂMPAGO",
"JÁ Q O CAFÉ TÁ CARO ECONOMIZA NO GÁS", "PRA NÃO DEIXAR BOMBA DE FEDÔ PRO PROXIMO", "TEM HERDEIRO VINDO AÍ?",
"MESA LINDA PRA RECEBER OS MIGOS", "SOFÁZÃO PRA DESCANSAR NO FERIADO", "NIKE NUNCA ERRA".
Caps, 2-8 words, slang, augmentatives (-ão, -zinho), a use case or a joke, often tied to the calendar.
Headers appear only in the 2025 offers sampled; 2023 offers have none.

## The offer page (interstitial)

`promohub.com.br/ofertas/<id>` shows image, title, price, installments, the coupon with a "Copiar" button,
"Oferta da loja: AliExpress", age, and "O preço e disponibilidade do produto podem variar, pois as ofertas são por tempo
limitado." The "Pegar promoção" button goes to the affiliate URL. The clickref differs by surface:
`PROMOHUB` on the home feed vs `PROMOHUB-SPLIT` on the offer page, so they measure which surface converts.

## Stores and affiliate programs over time (sampled pages)

| Period | Stores | Amazon tracking tags |
|---|---|---|
| Jan 2023 (page 917) | Amazon only | per curator: promohub-ana-20, promohub-leo-20, promohub-eduheis-20, promohub-mateus-20, breno-fer-20, torolli01-20 |
| Aug 2023 (page 600) | Amazon 79, Magalu 15 | per category: geral0c0, beauty0a82, tecnologia099, mercado001, baby04373, bebidas09, games008d |
| May 2024 (page 300) | Amazon 74, Magalu 19, Casas Bahia, KaBuM, Pague Menos | geral, baby only |
| Mar 2025 (page 50) | Amazon 64, ML 19, Magalu 10, AliExpress 4 | geral, baby |
| Apr-Jun 2025 (pages 1-2) | Mercado Livre ~50, Amazon ~45, AliExpress, KaBuM, Samsung | geral-split-20 only |

- Shopee: zero offers in any sampled page.
- Mercado Livre links go through their ML affiliate social profile: `mercadolivre.com.br/social/promohub?matt_tool=82447353&...`.
- AliExpress and Samsung through Awin (`awin1.com/cread.php?awinmid=18879` AliExpress, `25539` Samsung).
  One Samsung link is a nested Awin link whose inner clickref is `GATUNO-SPLIT` under a different Awin affiliate id
  (903943 vs 1893804): possibly a partner's link reused, or a revenue-split arrangement. Unverified.
- Tags/clickrefs ending in `-split` from 2025 suggest a revenue split with a partner. Meaning unverified.

## Categories and groups

- Category = a WhatsApp group: `join.promohub.com.br/geral`, `join.promohub.com.br/baby`. Each category had its own
  Amazon tag (2023), so revenue per group was measurable.
- Group links go through Redireciona Zap (redirecionazap.com), a WhatsApp group link rotator, so one public link
  survives groups filling up (WhatsApp caps group size) and can be closed centrally.
- 2023 had 7 categories; by 2024-2025 only geral + baby remained. They pruned to what worked.
