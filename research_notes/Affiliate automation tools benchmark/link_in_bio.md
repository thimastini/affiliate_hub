# Link-in-bio and creator storefront tools for Brazilian achadinhos creators (as of Dec 2026)

Scope: general link-in-bio tools, creator storefronts, and Brazilian marketplace affiliate pages. Sources were searched on 2026-12-02. Most pricing and feature claims come from third-party aggregators; where the official page was blocked or returned only a title, this is flagged. Verify prices on official pages before any benchmark decision.

## 1. Product adding, numbering and search (Linktree, Beacons, Bio.link, Linkpop, Stan, Shopee, Mercado Livre, ShopMy, LTK, Amazon)

### Takeaway
None of the general link-in-bio tools found auto-imports Shopee or Mercado Livre products from posts. Product-level catalogs exist mainly in storefront tools (Stan, Beacons store, ShopMy, LTK, Amazon). Numbered products with search-by-number are not a documented feature of any tool found, so our page's number-entry model is not matched by any benchmark in these sources. I found no source confirming a numbered-product or search-by-number feature in any of the listed tools.

### Cited Findings
- Linktree's Shopify integration lets a creator choose products or collections from a Shopify store and sync them to a Linktree page; the search found no Linktree-Shopee or Linktree-Mercado Livre import — [Linktree Shopify integration (PR Newswire)](https://prnewswire.com/news-releases/linktree-launches-shopify-integration-to-expand-creator-focused-features-301422169.html); [Linktree Shops app](https://apps.shopify.com/linktree-shops)
- Linktree's Premium tier is listed with "commerce" and "marketing integrations"; Pro with "advanced analytics, plus monetisation tools"; Free with "basic analytics"; no product import is mentioned for any plan — [Linktree pricing page, fetched](https://linktr.ee/s/pricing) (fetched; pricing values not shown on the page)
- Shopee's affiliate API is used by third-party plugins for keyword search and direct-URL import, with affiliate links generated automatically; this is a WordPress plugin, not a Linktree feature — [KeywordRush Shopee module](https://ce-docs.keywordrush.com/modules/affiliate/shopee)
- Shopee's affiliate dashboard offers a "Ofertas" tab and "Obter link" button, with a personalised link option whose "Sub_id" field carries keywords — [Canaltech guide](https://canaltech.com.br/apps/como-gerar-link-de-afiliado-na-shopee-guia-pratico/)
- Shopee "Link de Conversão" in the affiliate platform allows up to 5 links at a time — [E-commerce na Prática](https://ecommercenapratica.com/?p=43029)
- A Brazilian Shopee-affiliate guide says that after approval you can generate personalised links for products, stores or collections; the most direct mention of social-link collections is in a low-quality Scribd PDF with no named author — [Remessa Online](https://www.remessaonline.com.br/blog/shopee-afiliado); [Scribd PDF](https://pt.scribd.com/document/1059869374/AFILIADOS)
- A Shopee-affiliate guide says the affiliate dashboard shows commissions, conversion origin and URLs — [Canaltech](https://canaltech.com.br/apps/como-ser-um-afiliado-da-shopee/)
- Shopee's Brazilian affiliate page states the approved-creator link generation flow; the fetched page returned only its title, so its content could not be read — [Shopee affiliate portal](https://affiliate.shopee.com.br/)
- No official Shopee "vitrine" or link-in-bio showcase was found in search results; the only "vitrine de afiliados" hit was a Hostinger site-builder tab that is not Shopee-specific — [Recapio digest, Hostinger Brasil](https://recapio.com/digest/achadinhos-da-shopee-criamos-uma-funcao-inspirada-na-trend-by-hostinger-brasil)
- Beacons offers a storefront with product listings, managed through its store tooling — [Beacons store overview](https://help.beacons.ai/en/articles/4699009)
- ShopMy converts each product a creator adds into an affiliate link tied to each retailer/brand program; creators do not paste raw affiliate URLs — [ShopMy creator guide (via search summary)](https://shopmy.us/home/creators)
- LTK's Product Commission Comparison lets creators see all available commission rates for the same product across retailers — [LTK Creator announcement (BusinessWire)](https://businesswire.com/news/home/20240905548543/en)
- Amazon Influencer storefronts provide a customisable storefront and vanity URL after approval; onsite placement is separate and subject to Amazon selection — [Amazon Influencer program overview (Amazon)](https://www.aboutamazon.com/news/retail/how-amazon-influencer-program-works)
- Mercado Livre's affiliate program has two links-generation paths: the Barra de Afiliados and the Central de Afiliados e Criadores — [Mercado Livre programa (official home)](https://mercadolivre.com.br/l/afiliados-home)
- Koji shut down: Linktree acquired it in late 2023 and announced sunset on 31 January 2024; a 2026 review says sign-ups are disabled — [Linktree acquisition post](https://linktr.ee/blog/linktree-acquires-link-in-bio-platform-koji); [brandID review](https://brandid.app/reviews/koji/)

### Inferences
- A product-level numbered page (number to product, search by number, price and image refreshed from posts) is not a feature of any tool found here; our own page would be closer to a custom build than a benchmark replica. (Inference from absence of evidence in the sources above.)
- The Shopee-to-link-in-bio path used by creators is typically manual link generation plus a bio tool (Linktree, Reurl, similar), not an official Shopee showcase. (Inference from the Brazilian blog sources; not verified in any official Shopee document.)
- Auto-filling products from posts appears in the sources only as comment-automation tools for Instagram, not as a link-page feature; I found no tool that fills a link page from posts. (Inference.)

### Gaps
- Could not read the Shopee affiliate portal content (fetch returned only a title), so the official link-generation and collection features are unverified.
- No official Shopee source confirms a "vitrine" or numbered-product feature.
- No source found for Bio.link, Linkpop or Stan product-import mechanics beyond their pricing pages.

## 2. Affiliate-specific features (auto affiliate links, click analytics, commission tracking, integrations)

### Takeaway
Affiliate automation is native only in storefront-type tools (ShopMy, LTK, Amazon, Beacons Store). Linktree and Bio.link offer click analytics; Shopee and Mercado Livre provide affiliate dashboards with commission tracking. A Shopee-specific link-in-bio integration was not found.

### Cited Findings
- ShopMy pays commissions on purchases made through affiliate links; attribution uses the last clicked link before checkout; cookie window is set by each brand, from a single session up to 30 days — [ShopMy FAQ via search](https://shopmy.us/home/creators/affiliates)
- ShopMy commission rates typically range 10–30% depending on brand, calculated before tax and shipping — [ShopMy creator guide](https://shopmy.helpkit.so/earning-commission/3ViMaZXyQ1eDm8uT5tQWeC/what-is-an-affiliate-link/3ViMaZXyPZMRsDhymyDm3o)
- ShopMy's creator guide contains conflicting statements about whether rates shown are gross or net of the 82/18 split; a third-party review says this needs checking against a live account — [Foundry review](https://www.builtbyfoundry.io/blog/shopmy-review-2026-82-percent-11-dollar-payout-120-days)
- LTK: App Store listing says creators can earn up to 14% commission; third-party guides report 5–20%; LTK labels brands High/Medium/Low by net rate (11%+, 7–11%, 7% or less) — [LTK Creator App Store](https://apps.apple.com/us/app/ltk-creator-monetize-content/id632918824); [LTK application guide, Sirency](https://www.sirency.com/blog/ltk-creator-application-guide)
- Mercado Livre Afiliados: cap cited as 16%, with category-specific rates (e.g. Personal Care and Beauty 16%, Baby 14%) in a third-party article; payouts via Mercado Pago — [Mercado Livre programa oficial](https://mercadolivre.com.br/l/afiliados-home); [Divulganinja article](https://www.divulganinja.com.br/blog/mercado-livre-afiliados-10-perguntas-frequentes-erros)
- Mercado Livre discourages external URL shorteners and forbids links to homepage, daily deals, search results and category pages — [Mercado Livre, via Ecommerce na Prática](https://ecommercenapratica.com/blog/afiliado-mercado-livre/)
- Shopee: commission and status details ("Pendente", "Inválida", "Cancelada") are described only in a third-party guide; the fetched Shopee blog tag page did not contain them — [Shopee blog tag page](https://shopee.com.br/blog/tag/afiliadoshopee/)
- Shopee affiliate cookie validity is up to 7 days, and affiliate accounts need a public social profile and must be 18+ — [Canaltech](https://canaltech.com.br/apps/como-ser-um-afiliado-da-shopee/); [Shopee blog](https://shopee.com.br/blog/?p=45141)
- A third-party source reports Shopee affiliate rates from about 2% to 14% depending on seller type and category, and says self-purchases via the same IP/payment/account are cancelled — [unclik / blog via search](https://unclik.com.br/conteudos/?p=10072)
- Linktree free tier: basic analytics, unlimited links, themes (third-party description) — [Linktree pricing page](https://linktr.ee/s/pricing)
- Bio.link free tier includes customization, posts, embeds and analytics once a username is claimed (third-party) — [Creatorflow](https://creatorflow.so/blog/best-free-link-in-bio-tools/)

### Inferences
- Shopee and Mercado Livre commission tracking lives in each platform's own dashboard; third-party link-page tools would need to pull or re-enter data themselves. (Inference.)
- Click analytics are common (Linktree, Bio.link); conversion-level commission tracking is not documented for link-in-bio tools. (Inference from the sources.)

### Gaps
- No verified Shopee rate table from an official Shopee page.
- No source on whether Linktree or Beacons support Shopee or Mercado Livre affiliate link conversion.

## 3. Monetisation and pricing (BRL where available)

### Takeaway
Pricing for the general link-in-bio tools is in USD in all sources found; no BRL price was found for any of them. Stan and Beacons charge transaction fees on top of plan prices (Beacons 9% on Free/Creator, per one comparison). Official pricing pages were not readable for Linktree and Beacons.

### Cited Findings
- Linktree (third-party aggregators, conflicting): Free $0, Starter $8, Pro $15, Premium $35 per month — [Talkspresso](https://talkspresso.com/blog/linktree-pricing); a November 2026 check by elev8or lists Starter $9, Pro $17, Premium $35 — [elev8or](https://www.elev8or.io/blog/bio/linktree-pricing). Official page shows Free, Starter, Pro, Premium, with prices "shown in local currency" and no amounts in the fetched text — [Linktree pricing page](https://linktr.ee/s/pricing)
- Linktree commerce fees (third-party, unverified): Free 12%, Starter/Pro 9%, Premium 0% — [unilink.us / elev8or summary](https://www.elev8or.io/blog/bio/linktree-pricing)
- Beacons official help: Free $0, Creator $10/month or $100/year, Creator Plus $30/month, Creator Max $90/month — [Beacons pricing plans](https://help.beacons.ai/en/articles/4695681); Free and Creator carry a 9% sales fee (per a Beacons comparison page) — [Beacons vs Stan](https://beacons.ai/i/compare/beacons-vs-stan-store)
- Stan Store: Creator $29/month or $300/year; Creator Pro $99/month or $948/year; no free plan; no Stan transaction fee, processor fees apply — [Stan pricing blog](https://stan.store/blog/stan-store-pricing/); [checkoutpage](https://checkoutpage.com/blog/stan-store-pricing)
- Stan's terms reportedly allow account suspension and fund freeze at Stan's discretion — third-party claim, unverified — [CartMango](https://cartmango.com/stan-store-pricing/)
- Bio.link: free tier, Enterprise sales-led (xpay) — [xpay Bio.link](https://www.xpay.sh/saas-pricing/bio-link/)
- Linkpop: no authoritative pricing page found; Shopify-based free access per Taplink, requires a Shopify plan and charges sales commission — [Taplink review](https://taplink.at/en/blog/linkpop-vs-linktree.html)
- ShopMy and LTK earn creators commission only; no creator subscription fee found in the sources read — [ShopMy creator guide](https://shopmy.us/home/creators)
- Mercado Livre affiliate program is free to join (needs a Mercado Livre account; some sources add a Mercado Pago account and approval) — [Mercado Livre programa](https://mercadolivre.com.br/l/afiliados-home). Shopee joining cost was not confirmed from a readable Shopee source.
- Koji: free for creators before shutdown, with apps charging 5–15% on certain transactions (pre-shutdown, historical) — [brandID](https://brandid.app/reviews/koji/); [ecommerceparadise](https://ecommerceparadise.com/?p=46458)

### Inferences
- Pricing across tools is in USD and is not reliable from aggregators; official pricing for Linktree and Beacons must be checked before any BRL comparison.
- For a Brazilian creator, a free tier plus no transaction fee is the usual decision point; the sources show Stan and Beacons charge fees on sales, while ShopMy and LTK take commission only. (Inference.)

### Gaps
- No BRL pricing found for any tool; no official Linktree or Beacons pricing page readable.
- Shopee and Mercado Livre affiliate pages do not charge a fee to the creator; no source found that says otherwise.

## 4. Popularity among Brazilian achadinhos creators; complaints

### Takeaway
Linktree is the most visible link-in-bio tool among Brazilian achadinhos accounts in search results (multiple achadinhos Linktree pages). Popularity figures per tool were not found. Creator complaints found concern Shopee's general platform and fees rather than link-in-bio tools specifically.

### Cited Findings
- Multiple Brazilian achadinhos accounts use Linktree pages, e.g. linktr.ee/achadinhos1312 and linktr.ee/achadinhos__dacami — [linktr.ee/achadinhos1312](https://linktr.ee/achadinhos1312); [linktr.ee/achadinhos__dacami](https://linktr.ee/achadinhos__dacami)
- A Brazilian achadinhos guide says a free short link (e.g. Reurl) can be used as the bio link pointing to a Shopee affiliate link; the search summary did not name the page, so this is a weakly sourced claim — [Recapio digest, Hostinger Brasil](https://recapio.com/digest/achadinhos-da-shopee-criamos-uma-funcao-inspirada-na-trend-by-hostinger-brasil)
- Shopee-specific complaints on Reclame Aqui concern unclear commission and payment rules, and a 2024 complaint about commission for sellers who also promote their own store items (zeroed) — [Reclame Aqui: regras não claras de comissão](https://www.reclameaqui.com.br/shopee/regras-nao-clara-de-comissao-e-pagamentos_6DmOOswfEWCGHiDL/)
- Reclame Aqui lists 134,479 complaints about Shopee (Feb–Jul 2026), 66.6% resolved, average response time 15 days 12 hours — [Reclame Aqui, Shopee](https://www.reclameaqui.com.br/empresa/shopee/)
- Shopee's own statement on affiliate commission default: 10% default for new and existing users (per Shopee's reply in the Reclame Aqui complaint above)
- Shopee blog markets "achadinhos" as sharing finds and earning per sale — [Shopee blog](https://shopee.com.br/blog/achadinhos-da-shopee-descubra-as-melhores-ofertas-da-internet/)

### Inferences
- Linktree is the most common link-in-bio tool visible for Brazilian achadinhos accounts in this search (count-based, not a market share). (Inference from a small sample.)
- Commission cancellation and unclear payment rules are the main creator-side complaints in the sources, but no achadinhos-specific cancellation dataset was found.

### Gaps
- No market-share or usage data for Brazilian achadinhos creators by tool.
- No achadinhos-specific complaint dataset on link-in-bio tools.
- Reclame Aqui complaints are not verified for affiliate-only creators.

## Notes on age of information
- All pricing and feature data are 2026 aggregator or blog sources unless stated. Koji is discontinued (since January 2024). Older Stan and Beacons plan names (e.g. "Store Pro") appear in some sources and are superseded.
- Shopee and Mercado Livre official affiliate pages were mostly not readable in this pass; treat their feature claims as unverified until checked on the official portal.
