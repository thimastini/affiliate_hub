# Native affiliate tools and automation rules in Brazil (as of late 2026)

Scope: what each platform gives Brazilian affiliates natively, and the rules that limit automation. Sources are cited inline. Dates are as stated by each source. Where a source is secondary (blog, trade press, third-party tool vendor), it is flagged. Several official pages were blocked or not retrievable; those gaps are listed per section.

Research status: about 20 tool calls, WebSearch plus WebFetch. Mercado Livre's official affiliate page returned HTTP 403. The Shopee Brazil terms, the Amazon Brazil Operating Agreement and the official CONAR PDF were not read directly.

---

## 1. Shopee Affiliate Program (Brazil)

### Takeaway
Shopee Brazil runs a native affiliate program with an Open API (App ID and Secret from the affiliate dashboard). Commission rates differ widely between sources, so no single figure can be stated. The official Brazil terms, which govern automation, were not retrieved. Shopee Brazil terms on bots and automated posting are therefore unverified.

### Cited Findings
- Shopee's Brazil program launched with commissions described as "up to 14%" by category at launch. Source: [Tecnoblog launch article](https://tecnoblog.net/477797/exclusivo-shopee-lanca-programa-de-afiliados-no-brasil-com-comissoes-de-ate-14/). This article predates the current rate structure.
- Shopee's own Brazil blog describes an Extra Commission Program open to all affiliates, and says commissions are set per product, with rates varying by merchant. Source: [Shopee blog](https://shopee.com.br/blog/afiliado-shopee-comissao-pagamentos/). The blog excerpt did not show rate tables.
- Shopee's Brazil blog says individual affiliates (PF) are paid by the 10th of each month into ShopeePay, and business affiliates (PJ) by the 30th into a bank account. Minimum payout is R$30. Business affiliates are paid only after a nota fiscal is issued. Source: [Shopee blog, comissão e pagamentos](https://shopee.com.br/blog/afiliado-shopee-comissao-pagamentos/) (via search excerpt; the same page is listed in [Shopee blog tag page](https://shopee.com.br/blog/tag/afiliadoshopee/)).
- Shopee's blog states that questions about practices that could harm commissions or the affiliate account should be checked against the "Termos e Condições do Programa de Afiliados Shopee". Source: [Shopee blog, programa de afiliados](https://shopee.com.br/blog/programa-de-afiliados-shopee/). The terms text itself was not retrieved.
- Open API: a third-party actor describes it as GraphQL with HMAC-SHA256 signing, with a Brazil endpoint at `open-api.affiliate.shopee.com.br/graphql`. Source: [Apify Shopee Affiliate Products Finder](https://apify.com/viralanalyzer/shopee-affiliate-products) (third-party, unverified against Shopee docs). Credentials (App ID, App Secret) are obtained from the "Open API" section of the affiliate dashboard. Source: [Shopee Help, API Access](https://help.shopee.sg/10/article/191702-API-Access) (Singapore help center, not Brazil-specific). Approval timing of "5-15 days" comes from one third-party actor and is unconfirmed.
- Do not confuse with the Seller Open Platform API, which is a separate product. Source: [Go client note, go-shopee](https://pkg.go.dev/github.com/passwind/go-shopee).
- Shopee Video and Shopee Live are treated as qualifying traffic sources for affiliates in at least one third-party network. Source: [Ecomobi Passio, Shopee Brazil](https://ecomobi.com/shopee-brazil-affiliate-with-ecomobi-passio) (third-party network, not Shopee direct).
- Shopee Singapore help pages show Shopee Video commission changes effective 4 Sep 2026 (3% for all creator levels). Source: [Shopee Help SG, Shopee Video commission change](https://help.shopee.sg/portal/10/article/199073). This applies to the Singapore program, not Brazil. Do not transfer it to Brazil without confirmation.
- Shopee Brazil rate figures conflict across sources:
  - Direct program: roughly 3% to 15% by category (HostGator blog, [source](https://www.hostgator.com.br/blog/afiliado-shopee/)).
  - UpPromote directory: 3% on existing customers, 15% on new customers, and a 7-day cookie ([source](https://uppromote.com/affiliate-program-directory/shopee)).
  - Ecomobi network: up to 9% (publishers) or 10.5% (KOL/KOC), 30-day cookie ([source](https://ecomobi.com/shopee-brazil-affiliate-with-ecomobi-passio)).
  - Livestream program: up to 10% on qualifying sales ([UpPromote](https://uppromote.com/affiliate-program-directory/shopee)).
  - Cookie window conflicts: 7 days (UpPromote) versus 30 days (Ecomobi). Neither is confirmed by Shopee Brazil.
- Shopee's blog quotes a "R$20 thousand per month" average for the most active affiliates. Source: [Shopee blog](https://shopee.com.br/blog/afiliado-shopee-comissao-pagamentos/). This is a marketing claim and should not be used as a benchmark.
- Shopee Brazil affiliate membership was reported at about 2 million in January 2024 ([Mercado & Consumo](https://mercadoeconsumo.com.br/11/01/2024/ecommerce/programa-de-afiliados-da-shopee-atinge-a-marca-de-2-milhoes-de-membros-ativos/)). This is old and reported by press, not by Shopee.
- Shopee's rules on spam and automation (Brazil):
  - Brazilian guide (third-party, [divulganinja](https://www.divulganinja.com.br/en/blog/how-to-become-shopee-affiliate-checklist-2026/)) says SPAM causes immediate ban, and that Shopee runs automated traffic-origin tracking.
  - A rejection reason "SPAM/Fraud" appears in affiliate-network docs ([Involve Asia](https://helpcentre.involve.asia/portal/en/kb/articles/shopee-rejection-reason-spam-fraud)), indicating that Shopee flags promotional activity that violates its affiliate policy.
  - Shopee's Malaysia help center has a "Social Media Community Guidelines" page for affiliates ([Shopee Help MY](https://help.shopee.com.my/portal/10/article/140075-[ENG]-Shopee-Affiliates-Social-Media-Community-Guidelines)). The Brazil equivalent was not found. Check whether it applies in Brazil.
- No official Shopee Brazil page was found that explicitly permits or forbids automated posting. Commentary that "automation on your own channels is fine" comes from a vendor blog ([search summary, unverified]).

### Inferences
- Automated posting or bulk sharing of Shopee links is the main rule-risk. The published guidance (SPAM bans, traffic tracking) points to enforcement by traffic-origin and rejection reasons, not an explicit bot ban that was found.
- Rate and cookie data are unreliable across sources. Any benchmark should cite the affiliate dashboard directly rather than these figures.

### Gaps
- Shopee Brazil affiliate Terms and Conditions text (bots, automation, posting frequency, caps). Not retrieved.
- Current official Brazil commission table and any cap. Not retrieved.
- Official Open API documentation for Brazil (fields, rate limits). Only third-party descriptions found.
- Whether Shopee Video and Shopee Live are open to all Brazilian affiliates and at what commission. Only third-party sources.

---

## 2. Mercado Livre Afiliados (Brazil)

### Takeaway
Mercado Livre's affiliate program is run through the "Affiliates and Creators Hub" and an "Affiliate Bar". Links are created in the panel, not via a documented affiliate API. Developer API access is a separate program with its own terms. Official pages were mostly not retrieved (HTTP 403 on the program page), so rules here come from secondary sources.

### Cited Findings
- Link creation: the affiliate panel (Affiliate Bar or Affiliates and Creators Hub) lets creators pick a product and copy the link or product ID. Source: [Mercado Livre, Programa de afiliados e criadores](https://mercadolivre.com.br/l/afiliados-home) (search excerpt; page itself returned 403 on fetch); also [Mercado Livre, Comece a Recomendar](https://www.mercadolivre.com.br/l/comece-a-recomendar).
- Eligibility, from secondary sources: over 18, an active Mercado Livre account, own public and active channels declared at signup, and an active Mercado Pago account for payouts. Source: [Ecommerce na Prática, afiliado mercado livre](https://ecommercenapratica.com/blog/afiliado-mercado-livre/) and [Recapio digest](https://recapio.com/digest/afiliado-mercado-livre-como-funciona-cadastro-regras-e-como-ganhar-dinheiro-com-mercado-livre-by-may) (secondary).
- Attribution window: 24 hours from click to purchase, per one guide ([Ecommerce na Prática](https://ecommercenapratica.com/blog/afiliado-mercado-livre/)). Unverified against Mercado Livre.
- Commission rates vary by category. Cited examples: 16% for Personal Care and Beauty, 14% for Baby, and "up to 16%" in a general article. Source: [Recapio digest](https://recapio.com/digest/afiliado-mercado-livre-como-funciona-cadastro-regras-e-como-ganhar-dinheiro-com-mercado-livre-by-may) and [Ecommerce na Prática](https://ecommercenapratica.com/blog/afiliado-mercado-livre/). Rates change; check the panel's current table.
- Payouts: approved commissions are credited to the Mercado Pago account. Source: the same secondary sources. Payout frequency and minimum were not confirmed.
- Prohibited or penalized conduct (secondary): buying through one's own link, paid search-ad use, fraud attempts, and promotion in prohibited channels. Source: [Ecommerce na Prática](https://ecommercenapratica.com/blog/afiliado-mercado-livre/). Penalties include account cancellation and possible blocking of commission balances.
- Paid boosting of links is allowed on Instagram, Facebook, TikTok and Pinterest (per the same secondary source). Source: [Ecommerce na Prática](https://ecommercenapratica.com/blog/afiliado-mercado-livre/).
- The program was reworked for content creators (monetization by views and exclusive links). Source: [Diário do Comércio](https://diariodocomercio.com.br/economia/mercado-livre-reformula-programa-de-afiliados-para-criadores-de-conteudo/). Date not confirmed in the excerpt.
- Developer API: access is via the Developer Program and a developer application. Terms limit API use to facilitating and improving Mercado Livre's own services, require confidential keys, and allow Mercado Livre to charge for excess calls or cut access. Source: [Mercado Livre developer partner program](https://developers.mercadolivre.com.br/developer-partner-program) and [Mercado Libre Developer Terms](https://developers.mercadolibre.com.ar/en_us/mercado-libre-developer-terms-and-conditions) (AR terms, cited for structure only).
- Meta partnership: Mercado Livre was named as a Facebook affiliate partner for Latin America in March 2026. Source: [Meta, Brazil, March 2026](https://about.fb.com/br/news/2026/03/apresentando-uma-nova-era-de-descoberta-de-produtos-impulsionada-por-ia-e-criadores/). A later report describes Mercado Libre partnership for Facebook affiliates in Brazil and Mexico ([Meio & Mensagem, social commerce](https://www.meioemensagem.com.br/midia/meta-expande-recursos-de-commerce-em-seus-apps)).

### Inferences
- No public API for generating affiliate links was found. Link generation looks panel-only, so third-party tools generating links programmatically would be outside any documented path. This needs confirmation.
- Mercado Livre's stated constraints (declared channels, 24-hour window, bans for fraud and prohibited channels) apply regardless of automation.

### Gaps
- Official program terms (channel list, bot and automation rules, payout schedule). Blocked (403).
- Whether an affiliate-scope API exists. None found.
- Official current commission table. Not retrieved.

---

## 3. Amazon Associados (Brazil)

### Takeaway
Amazon Associados Brazil uses SiteStripe and link builders in the Associates panel. Creators API is the successor to the PA-API, which Amazon says is deprecated (sources differ on whether 15 May 2026 is the cutoff). Access to Creators API requires an accepted Associates account and, for PA-API-style access, qualifying sales. Brazil-specific API requirements were not published on the pages retrieved. The Operating Agreement, which governs automation and price display, was not read.

### Cited Findings
- Creators API eligibility (official docs, global): an Associates account with final acceptance; sign-up is for associates who have referred qualified sales; only the primary account owner can register. Source: [Amazon Creators API, register](https://affiliate-program.amazon.com/creatorsapi/docs/en-us/onboarding/register-for-creators-api).
- Creators API is limited to the marketplace where the associate is registered. Source: [Amazon Creators API, welcome](https://affiliate-program.amazon.com/creatorsapi/docs/en-us/introduction) (search summary; the page exists but this specific line is from search excerpts).
- Registration limits: two applications per store, up to two credential sets per application. Source: [Amazon Creators API, register](https://affiliate-program.amazon.com/creatorsapi/docs/en-us/onboarding/register-for-creators-api).
- Brazil appears only in the country selector of the Creators API docs. No Brazil-specific requirements were found there. Source: same page.
- PA-API deprecation: one Amazon page reports PA-API will be deprecated on 15 May 2026, so new integrations should target Creators API. Source: [Amazon Creators API docs](https://affiliate-program.amazon.com/creatorsapi/docs/) (date given on Amazon page per search excerpt; not verified in full).
- The Creators API docs say integrations must follow the Operating Agreement and Program Policies. Source: [Amazon Creators API, register](https://affiliate-program.amazon.com/creatorsapi/docs/en-us/onboarding/register-for-creators-api). Their text was not retrieved.
- Brazil signup (third-party guide): free, 18 or over, valid CPF, Brazilian bank account, an active public channel. Source: [Plusdin, como ser afiliado da Amazon](https://plusdin.com.br/como-ser-afiliado-da-amazon/) (third-party, unverified against associados.amazon.com.br).
- Brazil commission rates: one third-party source says 7% to 13%, with payment up to 60 days after purchase if no return. Source: [Divulganinja, Amazon Associados FAQ](https://www.divulganinja.com.br/en/blog/amazon-associates-faq-commissions-prime-subscription-bonuses-2026) (vendor of automation tools; treat as unverified).
- Rules on automated posting and price display: no official text retrieved. Vendor blogs (Divulganinja, which sells automation) claim "responsible" automation is compliant, citing no official rule. Source: [Divulganinja, regras e aprovação de canais](https://www.divulganinja.com.br/blog/programa-associados-amazon-regras-aprovacao-canais-divulgar-transparencia). Prohibited behaviors listed there (self-purchases, misleading prices, false urgency, original content requirement) are third-party summaries.
- The Brazilian privacy policy for the Amazon Associates program was updated per iubenda. The cited sections of the Operating Agreement (5 and 12) could not be read in the retrieved text. Source: [iubenda help](https://www.iubenda.com/pt-br/help/44172-programa-de-associados-da-amazon-adicoes-a-politica-de-privacidade/).

### Inferences
- Amazon's Creators API documentation covers registration and limits only. Rate limits, caching and price-display rules are not in the retrieved text, so any tool must check the Operating Agreement and API docs directly.
- Brazil-specific eligibility for Creators API is not confirmed on official pages.

### Gaps
- Brazil Operating Agreement and Program Policies: automation, price display, caching. Not retrieved.
- Creators API rate limits and throttling. Not on retrieved page.
- Whether Creators API is available to all Brazilian Associates or only those with qualifying sales. Not confirmed for Brazil.
- Official Brazil commission table. Third-party only.

---

## 4. TikTok Shop, Instagram/Facebook, YouTube Shopping and Pinterest (Brazil)

### 4a. TikTok Shop Brazil affiliate program (2026 status)

#### Takeaway
TikTok Shop Brazil is live (launched May 2025) and runs an affiliate program for creators. Entry requires 1,000 followers, age 18+, and identity verification via TikTok Studio. Commissions are set per product by brands. Official eligibility text was not read directly; the 2026 rules come from guides.

#### Cited Findings
- TikTok Shop Brazil launched in May 2025 ([TikTok Newsroom, PT-BR](https://newsroom.tiktok.com/tiktok-shop-cresce-102-vezes-em-seu-primeiro-ano-no-brasil?lang=pt-BR)). Newsroom reports 102x growth in average daily goods volume between May 2025 and May 2026; this is the platform's own claim.
- Entry requirements (multiple 2026 guides): 1,000 followers minimum for e-commerce permissions, age 18+, enrolment via TikTok Studio, identity verification. Source: [viniensina, TikTok Shop afiliado 2026](https://viniensina.com.br/tiktok-shop-afiliado/) and [BP Money](https://bpmoney.com.br/?p=423672). One guide cites a Brazil eligibility policy "updated July 2026" (not verified). Also reported: at least one content post in the last 30 days (BP Money).
- Commission: no fixed rate; the brand sets a commission per product, paid when a purchase is attributed to the creator. Source: [gameoverdrive, como ser afiliado TikTok Shop](https://gameoverdrive.com.br/como-ser-afiliado-tiktok-shop/) (secondary).
- Black Friday 2026 campaign window reported as 27 Oct to 12 Dec 2026. Source: [TikTok Shop Brazil, guide coverage](https://viniensina.com.br/tiktok-shop-afiliado/) (secondary).

#### Inferences
- The TikTok Shop affiliate flow is in-app (TikTok Studio); API or bulk link automation is not documented for affiliates in what was retrieved.

#### Gaps
- TikTok Shop Brazil affiliate terms, automation and bot rules, official API for affiliates. Not retrieved.

### 4b. Instagram and Facebook (Meta) affiliate and shopping features in Brazil

#### Takeaway
Meta announced in June 2026 that creators in 22 countries, Brazil included, can add affiliate links or tag catalog products on Instagram. Facebook affiliate partners include Mercado Livre in Latin America, and Shopee in Asia. Commission is set by the partner, not Meta. No Brazil-specific Meta policy text was read.

#### Cited Findings
- Instagram: creators in 22 countries, Brazil included, can add affiliate links or tag catalog products directly on Instagram, per Meta's June 2026 Cannes announcement. Source: [Meta Brasil, Cannes 2026](https://about.fb.com/br/news/2026/06/cannes-2026-novas-maneiras-de-transformar-a-descoberta-em-compra-na-meta/).
- Reels product tagging is live in Brazil, with up to 30 items per Reel per Digital Trends. Source: [Digital Trends](https://www.digitaltrends.com/social-media/you-are-about-to-see-a-flood-of-product-recommendations-on-instagram-and-facebook/) (secondary).
- Facebook affiliate partners (March 2026): Amazon, Temu and eBay in the US; Mercado Livre in Latin America; Shopee in Asia. Partners pick products and set commissions. Source: [Meta Brasil, March 2026](https://about.fb.com/br/news/2026/03/apresentando-uma-nova-era-de-descoberta-de-produtos-impulsionada-por-ia-e-criadores/) and [Olhar Digital, 25 Mar 2026](https://olhardigital.com.br/2026/03/25/internet-e-redes-sociais/instagram-e-facebook-serao-invadidos-por-links-de-compras-entenda/).
- Olhar Digital reports Instagram does not require brand affiliation to add shop links, and that creators added shopping links without prior authorization before the official feature rollout. Source: [Olhar Digital](https://olhardigital.com.br/2026/03/25/internet-e-redes-sociais/instagram-e-facebook-serao-invadidos-por-links-de-compras-entenda/) (secondary, reporter's reading).

#### Inferences
- Meta's native features cover the core creator use case. Third-party automation for posting affiliate links in bulk is not an official Meta feature, so it sits outside any native channel.

#### Gaps
- Meta Brazil affiliate policy text (disclosure, automation, spam, bulk posting). Not retrieved.

### 4c. YouTube Shopping affiliate program, Brazil

#### Takeaway
Brazil is an eligible country for the YouTube Shopping affiliate program. Creators must be in the YouTube Partner Program (YPP) and meet its subscriber threshold, and must be invited. The official page prohibits routing non-YouTube traffic through affiliate links, and bans automated redirects and cookie stuffing.

#### Cited Findings
- Eligibility: YPP membership and subscriber threshold (number not stated on the official page), based in an eligible country (Brazil listed), with exclusions for music and Made for Kids channels. Source: [YouTube Help, Shopping affiliate program overview](https://support.google.com/youtube/answer/13376398?hl=en-GB). No publication date on the page; footer reads ©2026.
- Countries named on the official page include Brazil, plus Argentina, Germany, India, Indonesia, Japan, Korea, Malaysia, Mexico, Netherlands, Philippines, Poland, Singapore, Taiwan, Thailand, UK, US, and Vietnam. Source: same page.
- Other sources disagree on country count (12 vs 14), and one says a March 2026 change opened the program to creators with at least 500 subscribers (unverified). Source: [Quasa](https://quasa.io/pt/media/youtube-shopping-no-brasil-estar-no-ypp-nao-garante-convite) (secondary).
- Invitations are not guaranteed, even after applying. Source: same Quasa article (secondary).
- Automation and linking rules (official page): prohibited are routing traffic from non-YouTube sources, syndicating links on external sites, automated redirects, click injection, and cookie stuffing. Sharing Shopping affiliate links outside YouTube may lead to suspension of affiliate features. Bulk tagging of products in YouTube Studio is a documented feature with no stated limit. Source: [YouTube Help, affiliate program overview](https://support.google.com/youtube/answer/13376398?hl=en-GB).
- Shopee partnership with YouTube Shopping in Brazil is mentioned by Forbes Brasil. Source: [Forbes Brasil, Shopee](https://forbes.com.br/forbes-mkt/2025/10/shopee-quer-tornar-afiliados-milionarios-com-videos-online/) (secondary; date 2025).

#### Inferences
- YouTube's explicit anti-automation rules are the clearest published rule set among the platforms here. Auto-syndicating Shopping links from third-party sites or redirect tools is prohibited.

#### Gaps
- Exact subscriber threshold. Not stated on the official page.
- Brazil-specific YouTube Shopping rate table. Not retrieved.

### 4d. Pinterest and Shopee affiliate linking (Brazil)

#### Takeaway
Pinterest has a native integration with Shopee for Brazilian and Indonesian content creators. Once accounts are linked, Pinterest applies the creator's Shopee affiliate link to products tagged on a Pin. The page states no rules on spam, frequency, or disclosure.

#### Cited Findings
- Eligibility: linking a Shopee affiliate account is available to content creators in Brazil and Indonesia. Source: [Pinterest Creators, Conecte Shopee e Pinterest](https://create.pinterest.com/pt-br/blog/shopee-affiliate-linking/). The page is dated 18 September 2026.
- How it works: creators connect Pinterest to Shopee in Settings, the Shopee username shows on the Pinterest profile, and tagged products automatically carry the affiliate link ("Não é preciso copiar nem colar nada"). Source: same page.
- Shopee may promote a creator's content as a Pinterest ad at no extra cost. Source: same page.
- Pinterest announced the Shopee affiliate partnership for Brazil and Indonesia. Source: [Pinterest Newsroom PT-BR](https://newsroom.pinterest.com/pt-br/news/shopeexpinterest-affiliate-partnership/).
- The Pinterest page sets no explicit rules on spam, disclosure, posting frequency, or tagged-Pin limits. Automation there is limited to applying the link at tagging time. Source: [Pinterest Creators](https://create.pinterest.com/pt-br/blog/shopee-affiliate-linking/).

#### Inferences
- Pinterest-Shopee is a native alternative for Pin distribution that requires no third-party tool.

#### Gaps
- Pinterest's general posting and spam policies (not read here).
- Any Shopee-side limits for Pinterest-linked affiliate accounts.

---

## 5. Disclosure rules and automation/spam rules

### Takeaway
CONAR's influencer advertising guide was updated in 2026 (sources differ on the effective date: 13 May, or 1 June 2026). It requires clear ad labels such as "#publi" or "#publicidade", visible without tapping "more". It separates advertising, "activated messages" and organic content, and adds AI and minors rules. No official CONAR PDF was read. Platform-level rules on bulk posting are mainly published by YouTube and not by most others.

### Cited Findings
- CONAR updated its influencer guide in 2026. Sources differ on dates: Migalhas reports approval and publication on 13 May 2026 ([Migalhas](https://www.migalhas.com.br/depeso/456124/guia-conar-2026-o-que-todo-influenciador-precisa-saber-agora)); Contabilis reports effect from 1 June 2026 ([Contábeis](https://www.contabeis.com.br/artigos/77061/conar-novas-regras-para-influenciadores-e-ia-a-partir-de-1o-de-junho/)); Propmark reports effect from the 13th ([Propmark](https://propmark.com.br/digital/conar-atualiza-guia-de-publicidade-com-influenciadores-e-inclui-regras-sobre-ia/)). The guide replaces the 2020 edition.
- Disclosure: clear labels such as "#publi" or "#publicidade", visible without tapping "more", and platform "paid partnership" tools. Source: [Propmark](https://propmark.com.br/digital/conar-atualiza-guia-de-publicidade-com-influenciadores-e-inclui-regras-sobre-ia/) and [Propmark op-ed](https://propmark.com.br/artigos/o-novo-guia-do-conar-para-influenciadores-e-os-riscos-da-falta-de-transparencia/).
- Three categories: advertising, "activated messages" (gifts, invitations, experiences), and organic user content. Source: [Migalhas](https://www.migalhas.com.br/depeso/456124/guia-conar-2026-o-que-todo-influenciador-precisa-saber-agora).
- New areas: AI and virtual avatars, stronger rules for child and teen audiences, and governance duties for brands and creators. Source: [Meio & Mensagem](https://www.meioemensagem.com.br/midia/conar-atualiza-guia-para-influenciadores-digitais) and [Mundo do Marketing](https://mundodomarketing.com.br/marketing-de-influencia-entra-na-era-do-compliance-apos-novo-guia-do-conar).
- Legal status: self-regulatory, not law, but widely followed. Source: [Migalhas, PDF](https://arq.migalhas.com.br/arquivos/2026/8/3a281ef1f278cd_omarketingdeinfluenciaentradef.pdf).
- Automation and spam: the strongest published rules are on YouTube (no syndication, no redirects, no cookie stuffing; see 4c). Shopee's policy is enforced through SPAM rejection (see section 1). Mercado Livre bans prohibited channels and self-purchase (see section 2). Amazon's rules were not retrieved (see section 3).

### Inferences
- Bulk or automated posting of affiliate links is not explicitly permitted by any native platform reviewed. The most concrete prohibitions are YouTube's and Shopee's SPAM enforcement. Each platform's current terms should be checked before building any posting automation.
- Disclosure is governed by CONAR (self-regulation) and not by the platforms alone, so an automation tool should add the disclosure label to posts for paid or affiliate content.

### Gaps
- The official CONAR guide text (conar.org.br). Not read directly.
- Official Shopee Brazil, Mercado Livre, Amazon and Meta automation text. Not retrieved.

---

## Summary of verifiable gaps (for the report writer)
- Shopee Brazil terms (automation, commission table, Open API docs): not retrieved; only blogs and third-party sources.
- Mercado Livre official program page: HTTP 403; API-for-links not found.
- Amazon Brazil Operating Agreement and Creators API Brazil eligibility: not retrieved.
- TikTok Shop Brazil affiliate policy: guides only.
- Meta Brazil affiliate policy: announcements only.
- CONAR guide: secondary commentary only; effective date disputed.
- Commission rates for every platform in Brazil: conflicting or unofficial; do not use for benchmarking without confirmation from the affiliate dashboard.
