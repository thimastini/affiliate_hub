# Affiliate automation tools benchmark

How the Achadinhos Hub compares with the tools Brazilian affiliate creators use today, where it is behind, and where it can grow. Research date: 2 December 2026. The notes behind it, with every source, are in `research_notes/Affiliate automation tools benchmark/`.

## Summary

No single tool does what the hub does. The market is split into five kinds of tools, and a creator who wants the hub's whole chain today has to combine three or four of them:

- **Offer bots** (DivulgaNinja, Divulgador Inteligente, Busqy) find deals and fire them into WhatsApp groups and Telegram. They cover more marketplaces than we do, but they do not post to Instagram, TikTok, YouTube or Pinterest, show no review step, and report no commissions.
- **Social schedulers** (mLabs, Buffer, Later, Metricool) post to almost all our networks, but none of them publishes to Telegram, and none knows anything about products, affiliate links or commissions.
- **Link-in-bio tools** (Linktree and others) are filled by hand. None found numbers products or fills itself from posts.
- **AI video tools** (Pippit, Creatify) turn a product link into a short video. This is the one thing they do that we cannot.
- **The platforms themselves** are moving in: Pinterest now adds Shopee affiliate links natively, and Instagram lets Brazilian creators add affiliate links. None of them explicitly allows bulk or automated posting.

The hub's real edge is the chain: it picks products, writes a draft for each network, waits for a human to approve each post, publishes to seven networks, keeps a numbered link page up to date, and imports commissions per post. Its biggest gaps are WhatsApp, other marketplaces (Mercado Livre, Amazon), and video for people who don't record their own.

## What each kind of tool does

| Kind of tool | Examples | What it does well | What it doesn't do |
|---|---|---|---|
| Offer bots | DivulgaNinja, Divulgador Inteligente, Busqy | Many marketplaces; WhatsApp groups; automatic deal search on top plans | No Instagram, TikTok, YouTube or Pinterest; no review step found; no commission reporting found |
| Social schedulers | mLabs, Buffer, Later, Metricool, Hootsuite | Most networks, calendars, approval on paid tiers, AI captions | No Telegram; nothing about products, affiliate links or commissions |
| Link-in-bio | Linktree, Beacons, Bio.link, Stan | Free tiers, click analytics, very widely used by achadinhos accounts | Filled by hand; no numbering; no Shopee or Mercado Livre import |
| AI product video | Pippit (CapCut), Creatify, HeyGen, Arcads | Product link to short video, voice, avatars | No affiliate workflow; extraction can invent claims |
| Native platform tools | Shopee portal and Trends, Pinterest–Shopee link-up, Instagram affiliate links, TikTok Shop, YouTube Shopping | Free, official, no ban risk | One platform each; nothing posts across networks |

## Feature benchmark

"Not found" means the research did not find it on the vendor's pages, not that it is proven absent. Prices are as reported, mostly from third-party pages, and are unverified.

| | Achadinhos Hub | DivulgaNinja | Divulgador Inteligente | Busqy | mLabs | Buffer / Later | Linktree | Pippit / Creatify |
|---|---|---|---|---|---|---|---|---|
| Marketplaces | Shopee | Shopee, Amazon, ML and 8 more | 100+ stores (claim) | Shopee, Amazon, ML | n/a | n/a | n/a | Any product URL |
| Finds products itself | Yes, scored by commission and demand, per niche | Yes (Pro and Master plans) | No, user pastes links | Monitors offers (competitor's claim) | No | No | No | No |
| Writes the post with AI | Yes, one text per network | Image credits only | Descriptions, story images | Text and image credits | Captions, hashtags | Captions | No | Video scripts |
| Human approves each post | Yes, always | Not stated | Not stated | Not found | Yes | Paid tiers only | n/a | n/a |
| Telegram | Yes | Yes | Unclear | Yes | No | No | n/a | No |
| WhatsApp | **No** | Yes (up to 10 groups) | Yes (top plan) | Yes | Listed, not publishing | No | n/a | No |
| Instagram, Facebook, Threads | Yes | No | No | No | Yes | Yes | n/a | Not confirmed |
| Pinterest | Yes (app pending Pinterest approval) | No | No | No | Yes | Yes | n/a | No |
| TikTok | Yes (draft or private until TikTok's audit) | No | No | No | Yes | Yes | n/a | Scheduling (Pippit) |
| YouTube Shorts | Yes | No | No | No | Yes | Yes | n/a | Not confirmed |
| Makes the video | **No, uses the creator's own** | No | No | No | No | No | n/a | Yes |
| Numbered link page, filled from posts | Yes | No | No | No | No | Later has a link-in-bio | Manual, no numbers | No |
| Commissions imported | Yes, per post via Shopee `sub_id` | Not described | Not described | Not found | No | No | No | No |
| Click counts | Not built | Not described | Google Analytics on top plan | Not found | Network stats | Network stats | Yes | No |
| Ad disclosure (#publi) | Added by code, visible without "mais" | Not stated | Not stated | Not stated | Manual | Manual | n/a | n/a |
| Entry price | Free (own use) | R$49,90/mo | Unconfirmed | R$69/mo (annual) | R$29,90/mo per brand | US$6 per channel / US$25 | Free; paid from about US$8 | Free tier; from US$10 |

Sources: offer bots in `offer_bots.md` ([DivulgaNinja](https://www.divulganinja.com.br/), [price table](https://www.divulganinja.com.br/blog/divulga-links-planos-precos-comparativo), [Divulgador Inteligente](https://www.divulgadorinteligente.com/), [Busqy comparison](https://www.divulganinja.com.br/blog/divulganinja-x-busqy-comparativo-2026/)); schedulers in `social_schedulers.md` ([mLabs](https://www.mlabs.com.br/integracoes), [Buffer](https://buffer.com/pricing.md), [Later](https://later.com/pricing/)); link pages in `link_in_bio.md`; video tools in `discovery_and_ai_video.md` ([Creatify](https://creatify.ai/pricing), [Pippit](https://www.pippit.ai/)).

## Where the hub is ahead

1. **Telegram plus the big video networks, in one place.** No scheduler reviewed publishes to Telegram ([Buffer](https://buffer.com/pricing.md), [Later](https://later.com/pricing/), [mLabs](https://www.mlabs.com.br/integracoes)), and no offer bot posts to Instagram, TikTok or YouTube. The hub does both.
2. **A review step on every post.** Schedulers sell approval only on higher tiers (Buffer Team, Later Growth, Metricool Advanced, Hootsuite Advanced), and no offer bot shows one. It is also what Pinterest's rules ask for, and it's the hub's best defence against Shopee's spam enforcement ([Involve Asia on Shopee's "SPAM/Fraud" rejections](https://helpcentre.involve.asia/portal/en/kb/articles/shopee-rejection-reason-spam-fraud)).
3. **Commissions per post.** Link pages give clicks and schedulers give network stats, but none of the tools reviewed connects a post to the commission it earned. The hub imports conversions and ties them to posts through Shopee's `sub_id`.
4. **The numbered link page.** None of the link-in-bio tools found numbers products or fills itself from posts. Achadinhos creators mostly use hand-made Linktree pages ([example](https://linktr.ee/achadinhos1312)).
5. **Compliance built in.** CONAR's 2026 guide asks for a "#publi" label visible without tapping "more" ([Propmark](https://propmark.com.br/digital/conar-atualiza-guia-de-publicidade-com-influenciadores-e-inclui-regras-sobre-ia/)). The hub adds it by code and keeps it in the visible first line. The tools reviewed leave it to the creator.

## Gaps

### Gaps to fix (they affect what already exists)

| Gap | Why it matters | Suggested fix |
|---|---|---|
| **TikTok posts stay private until TikTok audits the app** | TikTok's docs say unaudited apps can only post to private accounts ([TikTok Direct Post](https://developers.tiktok.com/docs/en/content-posting-api-reference-direct-post)). Today the hub sends drafts or private posts. | Apply for TikTok's Content Posting audit. Until then, keep the "draft in the app" mode as the default. |
| **Pinterest app denied** | Pinterest posting can't go live. Meanwhile Pinterest's own Shopee link-up adds affiliate links to tagged products with no app at all ([Pinterest Creators](https://create.pinterest.com/pt-br/blog/shopee-affiliate-linking/)). | Send the review ticket (drafted). In the Pinterest tab, also point creators to the native Shopee link-up, so Pinterest works for them either way. |
| **Instagram's daily publishing cap is not read** | Meta documents 100 posts per 24 hours per account through the API, and some sources say 50 ([Meta](https://developers.facebook.com/docs/instagram-platform/content-publishing/)). At a few posts a day this is far away, but a blocked post fails silently. | Low priority: read Meta's limit endpoint before publishing, and skip with a clear message when the cap is reached. |
| **Commission rates in scoring may be off** | Sources disagree widely on Shopee's rates (3% to 15%, cookie 7 or 30 days). | Keep scoring on the commission the API returns per offer, as the hub does, and never on a fixed table. No change needed if that already holds. |

### Gaps to grow into (new value)

| Opportunity | Evidence | Size of the gap | Effort and risk |
|---|---|---|---|
| **WhatsApp** | It's the main channel of every offer bot (DivulgaNinja, Divulgador Inteligente, Busqy). | Large: it's where the competition makes its money. | High risk. This research found no official way to post to WhatsApp groups. The bots' disconnect complaints ([Busqy on Reclame Aqui](https://www.reclameaqui.com.br/busqy-solucoes-em-marketing-e-tecnologia/nao-funciona-e-fica-desconectando-o-tempo-todo_UrK-XU2RFQVUZlXB/)) suggest unofficial connections; this is an inference, not confirmed. Look into WhatsApp Channels and the official Business API before anything else. |
| **Mercado Livre** | All offer bots support it. Commissions reported up to about 16% ([Exame](https://exame.com/revista-exame/boca-a-boca/)), and its affiliate base grew 342% in 2025. | Medium-large. | Medium. No affiliate-link API was found; links come from the affiliate panel. A first step could be accepting a pasted ML affiliate link on a draft, without discovery. |
| **Amazon** | All offer bots support it. | Medium. | Medium-high. The Creators API requires an accepted Associates account with qualifying sales ([Amazon](https://affiliate-program.amazon.com/creatorsapi/docs/en-us/onboarding/register-for-creators-api)), and PA-API was reported deprecated in May 2026. |
| **A video when the creator has none** | Pippit and Creatify turn a product link into a video ([Creatify](https://creatify.ai/pricing), from US$10/mo). Today TikTok, YouTube and Reels need the creator's own video. | Large for creators who don't record. | Medium. The low-risk version is a simple video built from the product photos with text overlays, with no AI avatars. Anything AI-generated needs TikTok's AI label and CONAR's AI rules. |
| **Click counts on the link page** | Linktree and Bio.link show clicks; it's the metric creators know. | Small but visible. | Low. Count taps on each numbered product on the public page. Combined with commissions, this gives conversion per post, which no one else shows. |
| **Trend signals in product picking** | Shopee Trends in the affiliate portal shows rising searches by category ([DivulgaNinja guide](https://www.divulganinja.com.br/blog/shopee-trends-afiliado-palavras-chave)). | Small-medium. | Unknown. Whether Trends has an API was not found; niche keywords could be seeded from it by hand. |
| **Instagram's native affiliate links** | Since June 2026, creators in Brazil can add affiliate links or tag catalog products on Instagram ([Meta](https://about.fb.com/br/news/2026/06/cannes-2026-novas-maneiras-de-transformar-a-descoberta-em-compra-na-meta/)). | Unknown. | Unknown. Whether the publishing API supports these links was not researched. Worth one check. |

### Not worth chasing now

- **A full scheduler for any content.** mLabs costs R$29,90/mo per brand, Buffer US$6 per channel. Competing there means competing on price with established tools; the hub's value is the affiliate chain, not generic scheduling.
- **AI avatars and spokesperson videos** (HeyGen, Arcads). They're expensive, quality reviews are mixed, and they carry the most disclosure risk.
- **TikTok Shop and YouTube Shopping affiliate programs.** Both are in-app programs with entry thresholds. YouTube's rules forbid sending outside traffic through its Shopping links or using automated redirects ([YouTube Help](https://support.google.com/youtube/answer/13376398?hl=en-GB)). They don't fit the hub's flow of posting Shopee links.

## If the hub opens to the public: price context

| Tool | Entry price (reported) |
|---|---|
| mLabs | R$29,90/mo per brand, 30-day trial |
| DivulgaNinja | R$49,90/mo (1 WhatsApp group) to R$89,90 (5 groups) |
| Busqy | R$69 to R$279/mo (annual) |
| Buffer | US$6 per channel/mo; approval from US$12 |
| Later | US$25/mo; approval from US$50 |
| Creatify | US$10 to US$136/mo for AI video |

A creator who wants the hub's chain today would pay for a scheduler plus an offer bot, roughly R$80 to R$120 a month, and still get no commission reporting and no numbered page. That suggests room for a single plan in that range. This is an inference; none of these prices was verified on the vendors' own pricing pages, and Divulgador Inteligente's buyers complain about cancellations and extra charges ([Reclame Aqui](https://www.reclameaqui.com.br/empresa/divulgador-inteligente/lista-reclamacoes/)), so simple billing would be a selling point.

## Suggested order

1. **Fix:** apply for TikTok's audit, send the Pinterest ticket, and add the native Pinterest–Shopee tip to the Pinterest tab.
2. **Quick win:** click counts on the numbered link page.
3. **Grow:** a photo-based video for TikTok, Reels and Shorts when the creator has no video.
4. **Grow:** Mercado Livre links on drafts.
5. **Research first:** an official route to WhatsApp, which is the largest gap but also the riskiest.

## How sure this is

- **Strong:** which networks each scheduler supports (official pages), the Instagram and TikTok API rules (official docs), Pinterest–Shopee linking (official page), and YouTube's rules (official help).
- **Medium:** the offer bots' features. Nearly all the material is DivulgaNinja's own marketing, including its write-ups of its competitors.
- **Weak:** almost every price. Most vendor pricing pages were blocked or blank, and prices come from third-party tables that disagree.
- **Not checked:** Shopee Brazil's affiliate terms on automation (never retrieved), Mercado Livre's program terms (blocked), Amazon's Operating Agreement, Publer, and more offer bots beyond the three found.
