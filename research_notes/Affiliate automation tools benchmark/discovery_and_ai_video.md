# Affiliate automation tools benchmark: discovery/analytics (A) and AI product-to-video (B)

Research date: 2026-12-02. Sources are mostly vendor pages, competitor blogs and affiliate blogs. Where a figure came only from a competitor or aggregator, that is said. Pricing in particular changes often; re-check before relying on any number.

## (A) Discovery and analytics

### Key question A1: What tools find trending or high-commission Shopee products in Brazil?

#### Takeaway
Shopee's own Portal do Afiliado (with its Shopee Trends panel) is the free starting point. Third-party Brazilian tools (ShoPro, DivulgaNinja) are paid, and their sources are mostly their own marketing. No independent review of them was found.

#### Cited Findings
- The Shopee Portal do Afiliado has a "Shopee Trends" panel that shows trending search keywords, with relative search volume (7 or 30 days, filterable by category) and associated products. Login is required. Source: [DivulgaNinja, Shopee Trends guide](https://www.divulganinja.com.br/blog/shopee-trends-afiliado-palavras-chave). The article calls it "a versão Google Trends da Shopee". It does not say Trends shows commission, and it does not say whether Trends is free. The article has no date but refers to 2026.
- The same search results list the Portal's "Gerador de Link" for creating affiliate links. Source: [Shopee Brasil affiliate blog search results](https://shopee.com.br/blog/programa-de-afiliados-shopee/) (search snippet, page not fetched).
- Third-party Shopee discovery tools: Afiliado ShoPro, a paid tool that claims to find viral products, create tracked links and track clicks ([Hotmart listing](https://hotmart.com/pt-br/marketplace/produtos/afiliado-shopro/K105858568H)). DivulgaNinja monitors trending products by sales volume, reviews and trends ([DivulgaNinja, viral products guide](https://www.divulganinja.com.br/blog/shopee-video-viral-afiliado)). Both are paid. Neither vendor's price was found in the sources I saw. Sources: search results only.
- A developer option: an Apify actor, "Shopee Affiliate Products Finder", extracts Brazilian Shopee affiliate data from the official Shopee Affiliate Open Platform GraphQL API. It needs technical skill ([Apify listing](https://apify.com/viralanalyzer/shopee-affiliate-products)).
- A non-tool method: watch which products go viral on Shopee Video ([DivulgaNinja, how to find viral products](https://www.divulganinja.com.br/en/blog/como-encontrar-produtos-virais-shopee/)).
- Shopee commission rates conflict across sources. One blog says 3% when the buyer already has a Shopee account and up to 15% for new buyers ([Canaltech, how to be a Shopee affiliate](https://canaltech.com.br/apps/como-ser-um-afiliado-da-shopee/); this is a summary from search, not fetched). Tecnoblog's launch article headlines "comissões de até 14%" ([Tecnoblog](https://tecnoblog.net/477797/exclusivo-shopee-lanca-programa-de-afiliados-no-brasil-com-comissoes-de-ate-14/)). Rates are not confirmed here; check the portal.
- Shopee cookie window is said to be 7 days ([Canaltech](https://canaltech.com.br/apps/como-ser-um-afiliado-da-shopee/)). Single source, from search.

#### Inferences
- Shopee Trends gives keyword demand, not commission per product. A tool that scores products by commission and demand must combine Trends or sales data with commission from the official Portal or the Open Platform API.

#### Gaps
- Pricing for ShoPro and DivulgaNinja was not found.
- No independent review of any Brazilian Shopee discovery tool was found.
- Whether Shopee Trends shows commission was not confirmed.

### Key question A2: Do Mercado Livre and Amazon discovery tools exist, and what are the commissions?

#### Takeaway
Mercado Livre has an official affiliate program (Programa de Afiliados e Criadores) with commissions reported at up to about 16%, varying by category. No discovery tool built specifically for ML was confirmed.

#### Cited Findings
- Mercado Livre's program pays commissions of up to about 16% depending on category. Source: [Exame, 27 Feb 2026](https://exame.com/revista-exame/boca-a-boca/), as summarized in search results. Exame also says the affiliate base grew 342% in 2025. The same 16% ceiling appears in [ecommercenapratica](https://ecommercenapratica.com/blog/afiliado-mercado-livre/). La Gaceta (Argentina) reports up to 15% for the Argentine program ([La Gaceta](https://www.lagaceta.com.ar/nota/1132967/economia/influencers-mercadolibre-plataforma-pagara-hasta-15porciento-venta-producto-recomendado.html)). Category rates are not published on the official page I could read.
- The official page https://www.mercadolivre.com.br/l/afiliados-home shows testimonials only, with no percentages in the returned content ([Mercado Livre](https://mercadolivre.com.br/l/afiliados-home)).
- Commissions are paid only when the sale is valid: buyer within the cookie window, order paid, delivered, not cancelled. Payment goes through Mercado Pago. Source: search summary of [Mercado Livre program FAQ snippets](https://www.mercadolivre.com.br/l/comece-a-recomendar) and [divulganinja, ML commissions 2026](https://www.divulganinja.com.br/blog/quanto-mercado-livre-paga-afiliados-comissoes-2026).
- In April 2026 Meta announced an integration with the ML affiliate program. Source: [Meio & Mensagem](https://www.meioemensagem.com.br/midia/facebook-afiliados-mercado-livre) (search snippet, not fetched).
- Amazon Brazil: not researched in this pass. Gap.

#### Gaps
- No Brazilian ML-specific discovery or analytics tool was confirmed.
- Amazon Brazil tools were not searched.

### Key question A3: Deal and price trackers used as sources (Pelando, Zoom, Buscapé, Promobit)

#### Takeaway
These are deal sources and price comparators, not affiliate analytics. None of the sources found describes an affiliate programme for them. Zoom and Buscapé are in the same group.

#### Cited Findings
- Zoom and Buscapé belong to the same group. Zoom bought Buscapé in 2019. Zoom shows price history and alerts; Buscapé points more to small retailers. Source: [Zoom](https://www.zoom.com.br/) and search summaries. Not fetched.
- Promobit is a community deal site. Offers are posted by users and the platform checks store safety before approving them ([Promobit app listing](https://apps.apple.com/BR/app/id1112648085)).
- Pelando is a collaborative deal site where users post discounts, coupons and promotions ([search summary](https://www.zoom.com.br/)). Only a summary was seen.
- None of the four was found to publish affiliate commission or sign-up terms in the sources read.

#### Gaps
- Affiliate terms of Pelando, Zoom, Buscapé and Promobit were not found. Check their own partner pages.
- No pricing data is relevant here, as they are free consumer sites.

### Key question A4: Spy/analytics tools for TikTok Shop (Kalodata, FastMoss) and Brazil coverage

#### Takeaway
Kalodata and FastMoss both cover TikTok Shop. Kalodata states Brazil coverage. Neither publishes a Brazil price in the sources read. Published prices conflict heavily across sources. Treat them as unverified.

#### Cited Findings
- Kalodata's knowledge base states that it has TikTok Shop data for Brazil among other markets, and that Brazil Basic covers Brazil research while US and multi-market research need other packages. Source: [Kalodata Knowledge Base](https://www.kalodata.com/knowledge.html) (search summary, not fetched).
- Kalodata's web pricing requires sign-in. A US App Store listing shows Basic at $45.99/mo and Starter at $49.99/mo. These are US prices, not Brazil. Source: search summary of [Creatify blog, Kalodata pricing 2026](https://creatify.ai/blog/kalodata-pricing-plans-and-what-you-ll-actually-pay-in-2026). Note that this is a competitor's blog. Another review there gives "from $99/mo" and a seven-day trial. The sources disagree.
- FastMoss does not show prices, per one guide. That guide lists Basic, Pro and Team plans. Source: [viniensina.com.br, TikTok Shop tools 2026](https://viniensina.com.br/melhores-ferramentas-tiktok-shop/). Copyfy, a competitor, lists FastMoss at $60/mo with no free trial ([Copyfy comparison](https://www.copyfy.io/pt/copyfy-vs/fastmoss)). Another guide says there is a 7-day free trial. Conflict noted.
- Market context: Momentum Works estimates TikTok Shop Brazil GMV at about R$5.3 billion in H1 2026, roughly 100 times the level since its May 2025 launch ([Momentum Works](https://momentum.asia/insights/detail/tiktok-shop-in-brazil-h1-2026)). Single source, estimate.

#### Gaps
- Brazil-specific plan prices for Kalodata and FastMoss were not confirmed.
- Whether either tool connects to posting was not found.

## (B) AI product-to-content tools

### Key question B1: Input and output of product-to-video tools (URL, photos, voiceover, captions)

#### Takeaway
Creatify and Pippit both turn a product link into a video. Pippit also accepts photos and offers Portuguese-relevant voice features, but no captions were confirmed for it. Quality and accuracy of URL extraction are reported as a risk.

#### Cited Findings
- Creatify's core feature is pasting a product URL. It pulls images, title and description, writes a script, adds an AI avatar and voiceover, and renders a short ad. Zeely warns URL extraction can miss details, invent claims, or use wording that does not match the landing page. Sources: [Predis.ai review](https://predis.ai/review/creatify-ai/) and [Zeely review](https://zeely.ai/blog/creatify-ai-review/). Both from search summaries.
- Pippit (formerly CapCut Commerce Pro) accepts links, files and media via "Anything to Video", plus photos for avatars, and offers AI dubbing and video translation. The page does not mention captions. Source: [Pippit homepage](https://www.pippit.ai/) (fetched).
- Pippit's Link to Video flow pulls product details from the URL, and lets the user edit the name, highlight features and choose images. Source: [Pippit, add product link feature](https://www.capcut.com/resource/turn-product-link-into-video-ad) and [Pippit resource](https://pippit.capcut.com/resource/maximizing-sales-with-capcut-commerce-pros-add-product-link-feature). Vendor material.
- Pippit has affiliate templates for Shopee and says affiliate links can be inserted into the video. Source: [Pippit Shopee affiliates template](https://www.pippit.ai/pt-br/templates/affiliates-shopee) (search result; vendor material).
- Pippit's help page describes attaching a product link to a video through a shopping-bag icon and a "Schedule" step, framed around TikTok ([Pippit, add product link to TikTok video](https://pippit.capcut.com/tools/add-product-link-to-tiktok-video)). Search summary.
- Arcads is an AI actor / UGC-ad generator. Its actor quality gets mixed reviews on Trustpilot, with some reviewers calling renders poor. Source: [Trustpilot Arcads pages](https://uk.trustpilot.com/review/arcads.ai?page=2) (search results).
- Opus Clip does not generate from products. It clips long videos into shorts. Source: [Opus Clip reviews, Capterra](https://www.capterra.com/p/10006559/Opus-Clip/reviews). Relevant to the repurposing workflow, not product-to-video.
- HeyGen does avatar video from a script; product-link input was not confirmed in the pages read.
- Canva AI, InVideo and Brazilian tools: InVideo appeared in search; its input and output were not checked. Canva AI and any Brazilian product-to-video tool were not researched in this pass. Gap.

#### Gaps
- Captions support for Pippit not confirmed.
- Output quality was not tested by me.
- Canva AI, InVideo and Brazilian tools not checked.

### Key question B2: Pricing

#### Takeaway
Credit-based pricing is the norm. Prices are published for Creatify, HeyGen and Opus Clip. Arcads publishes no price. Pippit publishes no price on its homepage.

#### Cited Findings
- Creatify (fetched from creatify.ai/pricing): Standard $10/mo annual ($15 monthly), 55 credits; Pro $38/mo annual ($55), 280 credits; Ultra $66/mo annual ($95), 730 credits; Business $136/mo annual ($195), 1,500 to 6,100 credits. Enterprise and Studio are "contact". API Starter $99 for 500 API credits. Free plan: 10 credits/mo, up to 2 video ads, exports watermarked, per the FAQ. Source: [creatify.ai/pricing](https://creatify.ai/pricing) (fetched). Other 2026 sources list a $39 Starter, a number that does not match the official page. Official page taken as authoritative.
- HeyGen (fetched from heygen.com/pricing): Free $0, 3 watermarked videos/mo, 1 custom avatar. Creator $29/mo ($24/mo annual), 600 credits, 1+ avatars. Pro $49/mo, 1,000 credits. Business $149/mo, 1,500 credits, 5+ avatars, plus $20 per extra seat. Enterprise: contact sales. The page does not state whether API is included; API has separate pricing. Source: [heygen.com/pricing](https://www.heygen.com/pricing) (fetched). Dev.to lists Pro at $99, which conflicts with the official page. Not used.
- Opus Clip: Starter about $15/mo and Pro about $29/mo ($14.50/mo billed yearly at $174). Credits are one per minute of source video. Sources disagree on allowances. One review says unused credits expire after 60 days. Sources: [Enrich Labs](https://www.enrichlabs.ai/blog/opus-clip-pricing), [quso.ai](https://quso.ai/blog/opus-clip-pricing), [dev.to review](https://dev.to/incubadora_6c1fc80706dda7/opus-clip-review-2026-ai-short-video-clips-5ck2). Third-party; check opus.pro/pricing.
- Arcads: no price on its site. Reviews report $110/mo Starter (10 videos) and $220/mo Creator (20 videos), Pro custom. Sources: [eesel.ai](https://eesel.ai/blog/arcads-ai-pricing), [Predis.ai](https://predis.ai/review/arcads/). Secondhand; trial status conflicts across sources.
- Pippit: no prices shown on pippit.ai. A "Start for free" button exists. Source: [Pippit homepage](https://www.pippit.ai/) (fetched).
- Predis.ai (a competitor) reports Creatify's Ad Agent used 11.5 credits for a 15-second ad. Competitor test; treat as indicative.

#### Gaps
- Pippit pricing unconfirmed.
- Arcads pricing unconfirmed on the vendor site.

### Key question B3: Direct publishing to TikTok, Reels or Shorts

#### Takeaway
Pippit has scheduled posting and a content publisher in its listed features. The other tools' direct-publish capability was not confirmed in the sources read.

#### Cited Findings
- Pippit lists schedule posting, a content publisher and analytics on its homepage, without naming TikTok, Reels or Shorts. Source: [pippit.ai](https://www.pippit.ai/) (fetched).
- Pippit's help page describes scheduling a post with a shoppable product link for TikTok. Source: [Pippit, add product link to TikTok video](https://pippit.capcut.com/tools/add-product-link-to-tiktok-video) (search summary).
- Creatify, Arcads, HeyGen, InVideo, Canva AI, Opus Clip: direct-publish capability not confirmed in the pages read.

#### Gaps
- Per-platform publish support for Reels and Shorts was not verified for any tool.

### Key question B4: AI-generated ad disclosure rules

#### Takeaway
TikTok requires an AI-generated label for realistic AI content in ads, applied in Ads Manager. Organic posts also get an AI label, self-applied or auto-detected. Reports that the ad rule started on 21 July 2026 come only from marketing blogs. The official policy text was not fetched.

#### Cited Findings
- TikTok's ad disclaimer documentation describes an AI-generated content disclaimer that adds a textual label saying the ad includes AI-generated content. Source: [TikTok Ads, about ad disclaimers](https://ads.tiktok.com/help/article/about-ad-disclaimers-in-tiktok-ads-manager) (search result, not fetched).
- For organic posts, creators apply the AI label when content is completely generated or significantly edited by AI. TikTok may auto-apply it using Content Credentials metadata. Source: [TikTok support, AI-generated content](https://support.tiktok.com/en/using-tiktok/creating-videos/ai-generated-content). The support page redirected to a TikTok FAQ page (id 7636670084747893268), which returned only a title. Content described from search summaries; not verified line by line.
- A marketing agency says TikTok updated ad policy on 21 July 2026 to require disclosure on all AI-generated content in ads. Source: [CommonThread](https://commonthreadco.com/blogs/coachs-corner/tiktok-ai-ad-disclosure-rules-ecommerce-2026). Single third-party claim; flagged as unconfirmed.
- Another source frames the ad requirement as covering realistic AI content only, and says it applies to paid ads, while organic posts fall under community guidelines. Source: [Stellar Search](https://www.stellarsearch.co.uk/insight/tiktoks-ai-ad-disclosure-rules-are-live-what-brands-running-ai-creative-need-to-do-now) (search summary). Sources conflict on scope.
- A September 2026 guide says disclosure is required for TikTok Shop promotion when content is fully generated or significantly edited, and that product claims must be accurate. Source: search summary of [Magic Hour, TikTok AI labels](https://magichour.ai/blog/tiktok-ai-generated-content-labels). US-focused.
- Brazil-specific rules (ANPD, CONAR) for AI-generated ads were not researched. Gap.

#### Gaps
- The exact TikTok ad policy text and the 21 July 2026 date are unconfirmed.
- Brazilian advertising rules (CONAR) were not checked.
- Meta and Shopee/ML disclosure rules were not checked.

## Brazilian creator tutorials

- Brazilian YouTube and blog tutorials on CapCut and Pippit for Shopee affiliates exist. The DivulgaNinja guide on CapCut for affiliates says the free CapCut version is enough for product videos ([DivulgaNinja, CapCut for affiliates](https://www.divulganinja.com.br/blog/capcut-afiliados-editar-reels-tiktok-vender-produtos)). That is a promotional blog for a related service. Only the search summary was read.
- A paid course "IA que vende" on Hotmart teaches turning images into AI videos for Shopee affiliates. No independent review was found ([Hotmart](https://hotmart.com/pt-br/marketplace/produtos/hagsxd-ia-que-vende-w7uer/V108479557J)).
- No independent, detailed, recent Pippit tutorial for Shopee affiliates was found in search.

## Summary for benchmarking our app

- Our app scores Shopee products by commission and demand. The closest official data source is the Shopee Portal and the Open Platform API, which the Apify actor uses. Shopee Trends gives demand only.
- Commission rates for Shopee are unclear. Sources say 3% to 15%, and up to 14%. Verify before using them as scoring inputs.
- Product-to-video: Creatify and Pippit match our "draft from product" idea most closely. Both take a product URL. Pippit also supports scheduled posting and Shopee affiliate templates.
- AI disclosure: any generated video we produce for TikTok ads needs an AI label. Confirm the current policy before shipping.

## Open items not covered in this pass

- Amazon Brazil affiliate tools.
- Canva AI, InVideo, Brazilian product-to-video tools.
- Official FastMoss and Kalodata Brazil plan prices.
- Pippit pricing.
- Brazilian advertising rules (CONAR) and any Brazilian AI-ad law.
- Pelando, Zoom, Buscapé and Promobit affiliate terms.
