# PromoHub deal community lessons

How PromoHub (promohub.com.br) runs its deal community, how it changed in 2025, and what the hub can take from it. Research date: 3 December 2026. The notes behind this report, with every source, are in `research_notes/PromoHub deal community lessons/`. The two notes marked "primary" come from PromoHub's own site and its public offer feed, read directly. The current WhatsApp format comes from a screenshot of one of their groups that the user shared on 3 December 2026.

## Summary

- **PromoHub was a curated deal community, not a tool.** A small team posted offers from Amazon, Magalu, Mercado Livre and others to a website feed and to WhatsApp groups, and earned affiliate commission. It never posted a Shopee offer.
- **It ran at a big scale, its website stopped, and its WhatsApp groups carry on.** About 205,000 offers went through the website feed between January 2023 and June 2025, around 92,000 of them still listed. At its peak it published about 170 offers a day. On 8–9 April 2025 it changed every Amazon tag to a new "-split" tag. On 26 April the website's posting fell from about 100 a day to about 2 a day, and the last website offer is dated 11 June 2025. The old `geral` join link now says "Campanha encerrada". But the WhatsApp groups are still posting: on 3 December 2026 the group "PromoHub - Ofertas #60" got Mercado Livre offers at 22:25 and 22:29. They now link straight to the store, with no website page in between. No public explanation of the change was found.
- **The parts worth copying are small and cheap.** They are a fixed deal-message format (hook line, struck-through old price, coupon, link, join link), a page of its own between the post and the store, one tracking code per group, and cutting categories that didn't earn.
- **The hub is already ahead on several fronts.** It tracks per post rather than per group. It publishes to seven networks rather than one. It uses only official APIs, and every post gets a human review before it goes out.
- **The biggest lesson is still a click page for Telegram and WhatsApp, but PromoHub itself dropped one.** Shopee gives no click data. The hub already counts clicks on its link page, so sending Telegram and WhatsApp posts through a page like PromoHub's old `/ofertas/<id>` would give clicks for those channels too. Shopee's terms ban automatic redirects but appear to allow a page where the user clicks through. PromoHub used such a page for 2.4 years and now links straight to the store. Why is unknown: it could be the extra click, the cost of running the site, or only the move away from Amazon.
- **Their sign-up funnel is the most copyable part today.** It runs from a landing page with a Meta pixel ("+180 mil membros", one button), or a Linktree, to a join page on their own domain. That page opens the WhatsApp app straight into the group being filled, which is now "Pegar Promo #622", even from inside Instagram's in-app browser.
- **What survived the change is the best signal.** The current posts keep the hook header, the old price ("De R$ 379 por R$ 199 em 6x") and the logo on the image. They dropped the website page, the join link and the emojis.
- **Don't copy the parts that look fragile.** Those are Amazon links through an in-between page, commission "splits" and sending 100+ offers a day. Relying on WhatsApp groups alone is still a risk, even though it has held for them so far.

## What PromoHub was

- The site's title is "A melhor comunidade de promoções do Brasil!". Each offer card shows a "Pegar promoção" button. The home page carries the disclosure that PromoHub may earn a commission.
- The public web has almost nothing else on it. No company name, CNPJ, press coverage, Reclame Aqui page or social profile could be tied to the brand. Its terms and about pages return 404. A TikTok account called @promohub_club exists, but nothing links it to this site.
- In January 2023 every Amazon link carried the tag of the person who posted it (`promohub-ana-20`, `promohub-leo-20` and four others). So it began as a team of about six curators, each earning on their own posts. That is the same shape as our multi-user hub. By mid-2023 the tags were per category instead, which suggests one owner was collecting the commission. That is a reading of the tags, not something PromoHub ever stated.

## How it worked

### Sources and stores

| | 2023 | 2024 | 2025 |
|---|---|---|---|
| Amazon | 82% | 76% | 56% |
| Magalu | 16% | 9% | 8% |
| Mercado Livre | 0.7% | 8% | 28% |
| Others (AliExpress, KaBuM, Casas Bahia, Samsung…) | ~2% | ~7% | ~8% |

- Amazon came first throughout, and Mercado Livre grew fast in 2025. Mercado Livre links went through their affiliate "social profile" (`mercadolivre.com.br/social/promohub?matt_tool=…`). AliExpress and Samsung went through Awin.
- Shopee appears in none of the 4,000 offers sampled. Their supply of offers was a different one from ours.

### One record per offer, and one message per offer

Each offer is stored with these fields:

- title, a hook header, store and category;
- price, old price, installments, coupon and a free-shipping flag;
- the affiliate URL and its tracking tag;
- an image, plus a second copy of the image with their logo;
- a ready-to-paste WhatsApp message.

The system builds that message from the fields, always in the same order:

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

- **The hook header is written by a person.** Examples: "WHEYZÃO NA TU RAL", "JÁ Q O CAFÉ TÁ CARO ECONOMIZA NO GÁS", "TEM HERDEIRO VINDO AÍ?". It runs 2–8 words in caps, uses slang and augmentatives, and gives a use case or a joke. Their use of it grew every year: 3.5% of offers in 2023, 14% in 2024, 51% in 2025. Coupons grew the same way: 3%, then 11%, then 28%.
- **The link goes to their own page, not to the store.** Every generated message links to `promohub.com.br/ofertas/<id>`.
- **Every post ends with the group's join link.** So every forwarded post also recruits new members.

### The message today (December 2026)

Two posts in the group "PromoHub - Ofertas #60" on 3 December 2026, from the user's screenshot:

- a photo with an "@promohub.br" logo in the corner;
- a hook header in caps (still the same voice);
- the product title in bold;
- one price line, "De R$ 99 por R$ 55 no Pix" or "De R$ 379 por R$ 199 em 6x";
- a `meli.la` short link straight to Mercado Livre. This looks like Mercado Livre's own short link, but no source we found confirms it.

There is no offer-page link, no join link, no coupon line and no emojis. Both posts are marked "Forwarded" and come from an admin account. That suggests one post is written once and forwarded to every numbered group. The group is admin-only, and its number (#60) suggests about 60 groups, but we don't know how full they are. Two posts are a small sample, so read this as "the format they use now", not as statistics.

### The offer page (until June 2025)

`promohub.com.br/ofertas/<id>` shows the photo, the price and the store. The coupon has a "Copiar" button, and a note says price and stock may change. The "Pegar promoção" button then goes to the store. The page lets them:

- let people copy the coupon before they leave;
- show the disclosure;
- change or retire a link after the post has gone out;
- possibly tell surfaces apart: Awin links carry the code `PROMOHUB` on the home feed and `PROMOHUB-SPLIT` on the offer page. The offer page was checked after the April 2025 "-split" switch, so the suffix may mark the split rather than the surface.

### Groups, categories and the join link

- Each category was its own WhatsApp group (`join.promohub.com.br/geral`, `/baby`). In 2023 each category also had its own Amazon tag, so they could see what each group earned.
- They cut from seven categories in 2023 (general, beauty, tech, grocery, baby, drinks, games) to two by 2024: general (74% of sampled offers) and baby (26%).
- The join link sits on their own subdomain and redirects through a group-link service (`redirecionazap.com/r/promohub-geral`). One public link can therefore move people to a new group when one fills up (WhatsApp caps groups at 1,024 people; Canaltech reported in November 2026 that the cap is rising to 1,500, not yet confirmed by WhatsApp), and it can be shut centrally. That link went through Grupos Inteligentes (`app.gruposinteligentes.com`), a group-management service, and then through `redirecionazap.com`. They shut it, but the groups carry on under numbered names, and new members now join through the funnel below.

### How people join now (December 2026)

```
Meta ads? --> geral-lp.promohub.com.br ---\
                                           +--> join page on their domain --> WhatsApp app --> "Pegar Promo #622"
Instagram bio? --> linktr.ee/promohub.geral -/
```

- **Landing page** (`geral-lp.promohub.com.br`): one screen, one button. "MELHORES PROMOÇÕES E CUPONS DIRETO NO SEU WHATSAPP", "GRUPO VIP", "100% GRATUITO", "OFERTAS com 50% 60% 70% OFF", "JÁ SOMOS +180 MIL MEMBROS". It carries a Meta pixel, which suggests paid Meta traffic, though we saw no ad. The pixel counts page views only, not button taps. The discount claim is far above their own median of 23%.
- **Linktree** (`linktr.ee/promohub.geral`): one button, "GRUPO DE PROMOÇÕES". It is probably the bio link of the "@promohub.br" Instagram account that appears on their images.
- **The join page** (`linktree.promohub.com.br/pgeral`, with the same page on `linktr.it`): a small script, not a plain redirect.
  - On Android it opens the WhatsApp app with an `intent://` link. Elsewhere it uses `whatsapp://chat?code=…`.
  - It retries a few times.
  - It falls back to the normal `chat.whatsapp.com` invite after about 1–2 seconds. Inside Instagram's or Facebook's in-app browser it waits a shorter time (1.1 s).

  So a tap in Instagram lands in the WhatsApp app, not on a web page that asks for a second tap. The page names one group at a time, so moving people to the next group is done on their server.
- **Group numbers:** the join page now fills "Pegar Promo #622", and your group is "PromoHub - Ofertas #60". So there are at least two numbered series, reaching the hundreds. 622 full groups would hold far more than the 180,000 members they claim, so many groups are not full, or the numbers skip.

## The numbers

From 4,000 offers sampled evenly across the whole feed. These figures show what PromoHub chose to post and when. They don't show what sold.

| Measure | Result |
|---|---|
| Offers per day (website feed) | ~130–173 in 2023, ~76 in 2024, ~100–128 in early 2025, ~2 after 26 April 2025. WhatsApp volume after that is not known. |
| Old price shown | 65% of offers |
| Discount, where shown | median 23% (half between 15% and 36%); only 7% above 50% |
| Price bands | 33% under R$50, 18% R$50–100, 16% R$100–200, 12% R$200–500, 7% R$500–1,000, 14% over R$1,000 |
| Coupon / free shipping / installments | 9% / 65% / 28% |
| Posting hours (São Paulo) | 69% between 13:00 and 21:59, 21% between 08:00 and 11:59, about 1% at 12h, almost none 03–06h. Measured on a second sample of 200 short blocks (about an hour each), because 100-offer pages can cover only a few hours in a busy period. The 12h gap holds: 6 of 200 blocks contain a 12h post, against 24 at 11h and 20 at 13h. |
| Reposts | 13% of rows repeat a product already in the sample, often minutes apart with another store or coupon |

## What changed in 2025

An earlier version of this report said PromoHub had ended. That was wrong: only the website feed stopped. The WhatsApp groups are still posting.

| Date | What happened |
|---|---|
| Up to 23 Mar 2025 | Feed: their own per-category Amazon tags (`geral0c0-20`, `baby04373-20`) |
| 8–9 Apr 2025 | Feed: they switch to `geral-split-20` and `baby-split-20`. From 14 April there are only split tags. |
| 23 Apr 2025 | Feed: last baby offer |
| 26 Apr 2025 | Feed: volume drops from ~100+ a day to ~2 a day |
| 11 Jun 2025 | Feed: last offer |
| 3 Dec 2026 | The old `geral` join link says "Campanha encerrada". The group "PromoHub - Ofertas #60" gets two Mercado Livre offers in four minutes, linked straight to the store. |

So the change looks like a move off the website and its offer page, not a shutdown. Mercado Livre had already grown from 0.7% of offers in 2023 to 28% in 2025, and both posts seen now are Mercado Livre. Nothing public explains the change. A few facts fit, without proving anything:

- A change in who received the Amazon commission ("split") came two and a half weeks before the website's volume fell.
- One Samsung link wraps another affiliate's Awin link (`GATUNO-SPLIT`). No partner called Gatuno could be found.
- In the US version of Amazon's terms, tags may be used only for the Associate's own commission, and diverting commission is banned. The Brazilian text could not be read.
- Amazon's US terms also exclude sales that arrive through an in-between site. Dropping the offer page fits that, but it may just be cheaper to run.
- Whether they still post Amazon offers at all is unknown: two posts are too few to say.

## Where the hub is already ahead

| Area | PromoHub | The hub |
|---|---|---|
| Attribution | One tag per curator, then per group or category; Awin codes `PROMOHUB` / `PROMOHUB-SPLIT` | Sub ID per channel and per post (`tg-123`), with commissions imported per post ([links.py:53](backend/app/services/links.py:53)) |
| Distribution | WhatsApp groups and one website | Seven networks through official APIs, plus a link page |
| Quality gate | Volume first (100+ a day, bursts up to ~700 a day) | Floors (rating ≥ 4.5, sales ≥ 50), scoring, human approval, 5 drafts a day by default |
| Ban risk | Lives inside WhatsApp, where blocked-account complaints on Reclame Aqui rose from 3,953 (Jan–Aug 2025) to 9,978 (Jan–Aug 2026) | No unofficial WhatsApp tools; WhatsApp text is copied and posted by hand |
| Reposts | Same product again minutes later | 14 days before a product is drafted again ([drafting.py:15](backend/app/jobs/drafting.py:15)) |

## What to learn, in order of value

1. **Send Telegram and WhatsApp links through a click page of our own.**
   - *Today:* Telegram and the WhatsApp text carry the Shopee short link directly. Clicks are counted only for link-page cards, from Caddy's log of `POST /c/<number>` ([bio.py:619](backend/app/services/bio.py:619)). Shopee offers no click report, so Telegram and WhatsApp have no click data at all.
   - *Change:* add a page per post (`/o/<number>`) on the existing public site, with photo, price and a button. The button reuses the same `POST /c/<number>` and then opens the Shopee link. Every channel would then report clicks. The page could also show "oferta encerrada" when a draft expires, instead of a dead deal.
   - *Rules:* Shopee §4.5 bans redirects that happen without the user's action. A page the user clicks through is not clearly banned. Amazon's US terms exclude sales that arrive through an in-between site, so this must stay Shopee-only unless the Brazilian Amazon text says otherwise.
   - *Unknown:* whether the extra click costs sales. No study was found. PromoHub sent every message through its page for 2.4 years, then dropped it and now links straight to the store. That counts against the page, though we don't know their reason. The case for us rests on click data, not on PromoHub. Measuring it is easy: send half the posts through the page and compare commission per post.
2. **Show the old price in the deal message.**
   - *Today:* the message shows only `✅ R$ X` ([compose.py:61](backend/app/services/compose.py:61)), yet we already store Shopee's discount ([records.py:53](backend/app/store/records.py:53)). PromoHub showed "de ~X~ por Y 🔥" on 65% of its website offers, and it still leads with "De R$ 379 por R$ 199" in the groups today.
   - *Change:* show the old price only when the discount looks believable. PromoHub's median was 23%, and only 7% of its discounts were above 50%. Shopee's list price is set by the seller and we can't check it. Advertising a discount that isn't real is a consumer-law risk.
3. **Put a join link in every Telegram and WhatsApp post, on a link we control.**
   - *Today:* our posts end at `🛒 link` and `#publi` ([compose.py:81](backend/app/services/compose.py:81)).
   - *Change:* add a line such as "📲 Entre no canal: <link>". The link should go through our own domain so the target can change later, as PromoHub did with `join.promohub.com.br`. That way a forwarded post recruits new followers, and old posts don't break if the channel or group changes.
   - *Make the join link open the app, not a web page.* PromoHub's join page opens the WhatsApp app directly, with an Android `intent://` link and a `whatsapp://` link. It falls back to the web invite after a second or two, and waits a shorter time inside Instagram. Our version would be one page on our domain, for example `/entrar`. For Telegram it would try `tg://resolve?domain=<channel>` and fall back to `t.me/<channel>`. This matters most for the Instagram, Threads and Facebook posts, whose links open in in-app browsers. No new tracking is needed, though the page could count visits the same way `/c/<number>` does.
   - *Caveat:* the two current PromoHub posts we saw carry no join link. They may now recruit some other way, or the link may have gone because the old one was closed. This lesson rests on their 2023–2025 habit.
4. **Report earnings per category, then cut what doesn't earn.**
   - *What PromoHub did:* it measured each group with its own tag and went from seven categories to two.
   - *What we can do:* our per-post sub IDs already link every sale to a product and its Shopee category. Resultados ([overview.py](backend/app/api/overview.py)) shows no category view yet. Adding one would make the Categorias choices a decision based on data. docs/18 already plans to learn by category.
5. **Use PromoHub's hook voice as a style reference for our kicker.**
   - *Today:* our kicker ("ACHADO PRA COZINHA!", [compose.py:75](backend/app/services/compose.py:75)) already fills the slot their header did.
   - *What their headers add:* they are concrete and slangy, and tied to a use or a moment ("SOFÁZÃO PRA DESCANSAR NO FERIADO"). That is a useful bar for the copywriter prompt (docs/08). Treat it as style guidance only, not text to reuse.
   - *Signal:* their header use rose from 3.5% to 51% of offers in two years, and both posts seen in December 2026 still open with one ("MODELO DA ARAMIS DIFERENCIADO"). It survived the switch to a leaner format, which suggests they find it worth the effort.
6. **Check the posting window against their hours.**
   - *Their hours:* almost nothing at 12h (about 1% of offers), and about 70% of offers between 13h and 22h.
   - *Ours:* the default 09/12/15/18/21 ([docs/16](docs/16-posting-times.md)) includes a 12h slot they skipped.
   - *Weight:* this is weak evidence, because it shows when they posted, not what sold. Our own Resultados by hour should decide.
7. **Logo on the image: low priority.** They made a second copy of each image with their logo, and the current posts still carry an "@promohub.br" logo. That helps on WhatsApp, where images get forwarded without the text, and matters less on our networks.

## What not to copy

- **Amazon links through an in-between page.** See item 1.
- **Commission "splits" or partner tags.** No program text found allows them. Amazon's US terms ban diverting commission.
- **High volume.** 100+ offers a day, in bursts, is the opposite of our curated 5 a day. Practitioners recommend 5–8 a day per WhatsApp group (docs/16).
- **Automating WhatsApp groups with unofficial tools.** That is still the highest ban risk (docs/07). WhatsApp Channels are the safer broadcast, but they give no link-click data. That is one more reason for the click page in item 1.
- **Inflated claims on the landing page.** "50% 60% 70% OFF" sits far above their own 23% median discount. Our pages should state what the deals really are.
- **Paid ads without checking the rules first.** Shopee §4.4(o) bans ads that carry Shopee links. An ad for a channel that carries no Shopee link isn't covered by the text we read, so ask Shopee before trying it.
- **Shopee and another store in the same post.** Shopee §4.3(d) bars links to other e-commerce sites in the same content. If the hub adds Mercado Livre or Amazon, each post must carry one store only.

## How sure this is

- **Strong:** the site and feed data. They were read directly, and anyone can repeat the checks with the query in the notes. They cover the website up to June 2025 only. They say nothing about the WhatsApp groups after that.
- **Thin:** the current format. It rests on two posts in one screenshot of one group.
- **Strong:** the join funnel. The landing page, Linktree and join page were read directly on 3 December 2026. Whether Meta ads feed the landing page is inferred from the pixel only.
- **Medium:** the program rules. Amazon's clauses come from the US site because the Brazilian pages returned 404. Mercado Livre's and Awin's terms could not be read at all.
- **Weak or missing:**
  - who runs PromoHub and why the website stopped;
  - what "-split" means;
  - how many groups there are and how full they are;
  - how many offers a day the groups get now, and which stores they come from;
  - whether every feed offer also reached a group.
- **Wayback Machine:** snapshots were not checked. Archive.org needs your approval in this session, and they would probably show group sizes and social links.
