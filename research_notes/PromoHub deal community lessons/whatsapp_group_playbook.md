# WhatsApp deal-group playbook (Brazil, 2024 to Dec 2026)

Scope: how Brazilian promo/"achadinhos" WhatsApp groups are run: link rotators, group and community limits, posting methods, ban risk, operating norms, monetization, and Telegram. The WhatsApp basics already in docs 04 and 07 and the offer_bots.md benchmark are not repeated; this file fills gaps.

Labels: **[confirmed]** = stated in a primary or news source I read. **[vendor]** = a seller's own marketing or an affiliate-training blog (treat as claims). **[inferred]** = my reasoning from the sources. Search-snippet-only facts are marked **[snippet]**.

Date check: today is 2026-12-03. Nothing here is older than 2024 except where marked.

## Key headline findings

- **Redireciona Zap could not be verified.** redirecionazap.com returned a 404 page, and no search found a product by that name. The closest real tools are Whats.ly, RedirectMais (its own help center), Linkly and WordPress "Redirect Links Randomizer". Treat the PromoHub stack as unverified until someone checks the live join.redirecionazap link behavior by reading (no sign-up).
- **Group size went up in late 2026.** WhatsApp groups are rolling out to 1,500 participants (from 1,024), gradually, reported 20 Nov 2026. Community sizes conflict across sources (see section 2).
- **Meta's business policy is about 1:1 messaging, not groups.** The WhatsApp Business Messaging Policy (last updated 23 Sep 2026) covers templates and opt-in. It has no rules on group messaging or adding people to groups. Channels guidelines (16 Feb 2024) have no promo-content rule either; the enforcement lever there is revoking an invite link.
- **Bans are rising.** Reclame Aqui complaints about account blocks/bans rose from 3,953 (Jan-Aug 2025) to 9,978 (Jan-Aug 2026), reported 23 Sep 2026 [confirmed]. No public ban-rate data exists for promo groups. The 2025 Meta scam-takedown (6.8M accounts) is about scam networks, not deal groups.
- **Nothing found on Channels analytics beyond basic metrics**, and no official API for Channels posting.

---

## 1. Link rotators: mechanics, vendors, pricing, metrics

### Takeaway
A rotator is a single public link that redirects each new visitor to the next WhatsApp group that has space, and the operator closes ("encerra") a group or campaign when it is full. Redireciona Zap specifically could not be verified. The usable alternatives are Whats.ly and RedirectMais (Brazilian, with vendor claims) and Linkly and WordPress plugins (generic). Pricing for the Brazilian tools was not visible in what I could read.

### Cited Findings
- Redireciona Zap: redirecionazap.com returns a 404 "página não encontrada" page on fetch — no product, mechanics, pricing or metrics could be read — [redirecionazap.com](https://redirecionazap.com) **[confirmed: 404]**.
- Whats.ly (Empreender): one link sends each visitor to several WhatsApp groups; the owner sets how many clicks must happen before it moves to the next group (the snippet gives examples 10-4, 10-5) — [Search result: Whats.ly via Nuvemshop app listing](https://www.nuvemshop.com.br/loja-aplicativos-nuvem/whatsly) **[snippet, vendor]**. Pricing exists per the listing but amounts were not shown **[gap]**. Dashboard shows conversions and scheduled messages to groups (snippet) **[vendor]**.
- Linkly "WhatsApp Rotator": generic link rotator; first step is copying each group's invite link; positioned for A/B and affiliate rotation — [linklyhq.com/support/whatsapp-rotator](https://linklyhq.com/support/whatsapp-rotator) **[snippet, vendor]**.
- WordPress plugin "Redirect Links Randomizer": random pick from a group list; can stop sending traffic to a group once it reaches its member limit — [pt.wordpress.org/plugins/redirect-links-randomizer](https://pt.wordpress.org/plugins/redirect-links-randomizer/) **[snippet]**. This is the closest open-source model of "close a full group".
- RedirectMais (help center, gitbook): "campanha" built from a WhatsApp community invite link; the help page I read covers only copying the community invite link, iOS-only, and does not describe rotation, slot-filling, closing, limits or metrics — [redirectmais.gitbook.io](https://redirectmais.gitbook.io/central-de-ajuda/gestao-de-grupos-e-comunidades-whatsapp/como-copiar-o-link-de-convite-da-comunidade-do-whatsapp-para-inserir-na-sua-campanha) **[confirmed: scope of page]**.
- Devzapp (group management, not only rotation): plans reported as R$147 to R$697 depending on number of groups — [Scribd doc, undated](https://pt.scribd.com/document/823204444/Devzapp) **[snippet, undated, weak]**. A Reclame Aqui complaint says a DevGrupos customer was told to create groups in batches of 9 after asking about ban risk for 18 groups, and reported contradictory advice — [Reclame Aqui: DevGrupos](https://www.reclameaqui.com.br/devzapp/devgrupos-problemas-de-funcionamento-suporte-confuso-e-cancelamento-bloqueado_XkfjIxm0Xr0S-bve/) **[snippet, individual complaint]**.
- Invite-link constraints: only group admins can generate invite links; admins can reset them; members can share links only if an admin enables it — [Search summary citing WhatsApp help; see Tecnoblog link guide](https://tecnoblog.net/responde/links-de-grupos-do-whatsapp/) **[snippet]**.

### Inferences
- A rotator is only as good as the admin rights you hold: each group needs an admin who can reset the link, so one link per group must be re-checked after resets.
- Rotator metrics are usually click counts and "joins" inferred from group member counts; I found no vendor documenting how a "join" is measured, so treat any join metric as unverified.

### Gaps
- Redireciona Zap mechanics, pricing and metrics: not found (site 404, no search hit).
- Whats.ly and Linkly paid-plan prices: not visible in the pages read.
- Whether rotators conflict with WhatsApp terms: no WhatsApp source on rotation was found.

---

## 2. WhatsApp limits relevant to deal groups (2025 to Dec 2026)

### Takeaway
Groups are moving from 1,024 to 1,500 participants (gradual rollout, Nov 2026). Community limits are reported inconsistently across Brazilian outlets; I could not confirm the current figure from an official WhatsApp page.

### Cited Findings
- Group limit 1,500 (from 1,024), gradual rollout on Android and iOS, applies also to groups linked to communities; announcement groups stay at 2,000; article dated 20 Nov 2026 — [Canaltech](https://canaltech.com.br/apps/whatsapp-libera-grupos-com-quase-50-mais-pessoas-veja-o-novo-limite/) **[confirmed as news report; not official]**. Same change reported by [Tecnoblog](https://tecnoblog.net/noticias/whatsapp-aumenta-limite-de-grupos-para-ate-1-500-pessoas/) **[snippet]**.
- Community limits conflict: Tecnoblog says a community can have up to 2,000 participants across up to 100 groups, each group capped at 1,024 — [Tecnoblog: comunidade](https://tecnoblog.net/responde/comunidade-do-whatsapp-o-que-e-e-como-funciona-a-ferramenta-que-reune-grupos/) **[snippet, conflicting]**. Nuvemshop says up to 5,000 people in a community, split across linked groups — [Nuvemshop](https://www.nuvemshop.com.br/blog/comunidade-whatsapp/) **[snippet, conflicting, vendor blog]**.
- Limit history per 4gnews: 100, then 256 (2016), 512 (2022), 1,024 (2022) — [4gnews](https://4gnews.pt/whatsapp-permite-grupos-ainda-maiores-eis-o-novo-limite-de-participantes/) **[snippet]**.
- Channels: no follower cap is claimed by WhatsApp in the sources I read; earlier docs say the same. Channels guidelines (effective 16 Feb 2024) say admins should avoid "muitas atualizações" or "baixa qualidade" updates, since recipients may unfollow; the only link rule is that WhatsApp may revoke a channel's invite link — [WhatsApp Channels guidelines](https://www.whatsapp.com/legal/channels-guidelines?lang=pt) **[confirmed]**. The guidelines have no promo or affiliate-link rule.
- Channel metrics (official help): owners and admins can see growth, reach and net follows, plus follower information — [WhatsApp FAQ: channel metrics](https://faq.whatsapp.com/1446688872845683/?helpref=faq_content) **[snippet, official]**. No click or link-level metric was found.
- Forwarding: WhatsApp's blog says forwarded channel updates include a link back to the channel — [WhatsApp blog: channels going global](https://blog.whatsapp.com/whatsapp-channels-are-going-global) **[snippet, undated in results]**.
- Channels API: none found (consistent with the existing docs). Third-party platforms (Infobip, Vonage, Bird, Telekom) list channel analytics for business accounts, not for consumer Channels; Infobip says deeper analytics need two-way API flows — [Infobip reports](https://www.infobip.com/docs/whatsapp/reports.md) **[snippet, vendor, business API]**.
- Announcement groups allow up to 2,000 members (Canaltech, above) **[confirmed]**. That "only admins post" is a group setting is my understanding of the app, not sourced **[inferred]**.

### Inferences
- For a deal feed, the Channel is the safer broadcast tool (no group-membership abuse), but it has no link-click data, so it cannot tell you which offer converts.
- Group caps of 1,024 to 1,500 mean rotators are needed to scale beyond one group, which is the core reason rotators exist.

### Gaps
- Official WhatsApp statement on the 1,500 rollout and community caps: not found on whatsapp.com or faq.whatsapp.com in my reads.
- Current Channels forwarding rules for external links: no official text found.

---

## 3. Posting to many groups: manual, API, unofficial, and ban risk

### Takeaway
The only official route for business messages is the Cloud API, and its policy (23 Sep 2026) covers 1:1 templates with opt-in, not group posting. Unofficial "WA Speed"-type senders and mass group adds are the highest-ban-risk methods. There is no public ban-rate data for deal groups.

### Cited Findings
- Business policy (last updated 23 Sep 2026): outside the 24-hour window only approved templates may be sent; contact requires opt-in; "Do not confuse, deceive, defraud, mislead, spam, or surprise people"; the policy has no rules on adding people to groups or group messaging — [WhatsApp Business Messaging Policy](https://whatsappbusiness.com/policy/) **[confirmed; redirected from whatsapp.com/legal/business-policy]**.
- Reclame Aqui / Tecnoblog (23 Sep 2026): complaints about blocked or banned accounts without clear reason from Meta: 9,978 in Jan-Aug 2026 vs 3,953 in Jan-Aug 2025 (+152%); also an August outage disconnecting many accounts, which Meta acknowledged could involve errors — [Tecnoblog](https://tecnoblog.net/noticias/whatsapp-banido-reclamacoes-sobre-bloqueios-de-contas-sobem-152/) **[confirmed: survey by Reclame Aqui, complaint counts, not ban counts]**.
- Reclame Aqui: users report numbers banned after using WA Speed; one says the ban came just from connecting WhatsApp Web, with no send in progress — [Reclame Aqui: WA Speed](https://www.reclameaqui.com.br/waspeed/wa-speed-com-problemas-de-banimento__puvyaCuU_O_S_FQ/) **[snippet, individual claim, unverified]**.
- Meta enforcement scale: about 6.8M accounts removed in H1 2025, mostly tied to scam centres — [BBC Brasil via O Povo, 6 Aug 2025](https://www.opovo.com.br/agencia/bbc/2025/08/06/whatsapp-apaga-68-milhoes-de-contas-ligadas-a-golpes.html) **[confirmed news; scam focus]**.
- Scam tactic: scammers add people to groups to send "offers" that are hard to report, since the user is removed after posting — [Tecnoblog](https://tecnoblog.net/noticias/whatsapp-golpistas-burlam-configuracao-para-adicionar-alvos-em-grupos/) **[snippet, date not shown]**. WhatsApp shows a warning when non-contacts add you to a group (per Tecnoblog and BBC coverage) **[snippet]**.
- Name-based bans: an older (8 Nov 2019) Tecnoblog report says groups with suspicious names got members banned; WhatsApp said it uses ML to detect violating accounts and that admins can restrict who renames groups — [Tecnoblog, 2019](https://tecnoblog.net/noticias/whatsapp-banindo-usuarios-grupos-nomes-suspeitos/) **[confirmed but OUT of range (2019); mechanism possibly still relevant]**.
- Vendor claims: Infobip says unofficial senders, parallel software and purchased lists violate the platform guidelines — [Infobip: o que é spam](https://www.infobip.com/pt/blog/o-que-e-spam) **[vendor]**. Selzy says joining many groups in a short time can look automated, and mass adds generate reports — [Selzy](https://selzy.com/br/blog/politicas-anti-spam-whatsapp/) **[vendor]**.
- Specific 2025-2026 bans of promo groups for spam: **not found**. A Maldita.es item about 2026 group removals for "spam" is flagged by Maldita as not verified — [Maldita.es](https://maldita.es/buloteca/claim/whatsapp-esta-eliminando-grupos-por-su-politica-de-seguridad-2026-flujo-excesivo-y-spam-y-denuncias-internas) **[unverified]**.

### Inferences
- The practical risk ranking for a small team: official Cloud API templates to opted-in users (lowest) < manual posting in own groups < rotators (low, they only redirect) < WA Web bots and mass group adds (highest). This ranking follows the policy text and complaint patterns, not measured ban rates.

### Gaps
- Ban rates per method: no source found.
- Meta policy on promotional content inside groups: none found in the business policy or Channels guidelines.

---

## 4. Operating norms that correlate with growth and retention

### Takeaway
Operator guides (all vendor or affiliate-training, undated or 2026-labelled) agree on: narrow niche, few good offers per day, verify each discount before posting, one trackable link per group, and a promise in the group name. No source gives a measured link between posts per day and retention.

### Cited Findings
- Narrow niche grows faster ("esse grupo foi feito pra mim") — [DivulgaNinja guides, 2026](https://www.divulganinja.com.br/blog/whatsapp-telegram-para-afiliados-guia-definitivo-2026/) **[vendor]**.
- Few good offers per day; verify the discount is real before posting, since posting any item for clicks becomes spam — same source **[vendor]**.
- Generate one link per channel/group to see which group actually sells — [DivulgaNinja: grupo de ofertas Shopee](https://www.divulganinja.com.br/blog/como-criar-grupo-de-ofertas-shopee) **[vendor]**.
- Clear promise in name and description, e.g. "Achadinhos até R$ 50" — [DivulgaNinja: encher grupo de vendas](https://www.divulganinja.com.br/blog/como-encher-grupo-de-vendas-no-whatsapp-que-realmente-compra) **[vendor, snippet]**.
- The operator guides I read do not state posts/day, posting hours, admin-only rules, or how expired offers are removed (gap, not a finding).
- Rules to check before join-link distribution: admins can rename, revoke or reset invite links; members may only share links if the admin enables it (see section 1).

### Inferences
- "Only admins post" fits the Channel-style feed and reduces spam reports; this is inferred, not sourced.
- Expired-offer handling (remove or mark) and coupon codes are common sense, not sourced.

### Gaps
- Posts per day, hours, descriptions, branded images, coupon use, own short-link use: no credible sourced figures found. Vendor guides mention them only in passing.

---

## 5. Monetization beyond commission

### Takeaway
The model is affiliate commission from the platforms (Shopee, Mercado Livre, Amazon and others). Earnings figures are vendor estimates. I found no credible data on sponsored posts, paid VIP groups or group sales.

### Cited Findings
- Affiliate model: the admin shares trackable links and earns commission when a sale completes; payment comes from the affiliate platform, not WhatsApp — [search summary of DivulgaNinja and other guides](https://www.divulganinja.com.br/blog/renda-extra-com-afiliados-como-comecar-do-zero) **[vendor]**.
- Payback time: first sales take 30 to 90 days with consistent effort — same guide family **[vendor]**.
- Earnings table: R$100 to R$500 per month for beginners with 500 to 2,000 followers — an affiliate blog table, no methodology **[vendor, unverified]**.
- Check the affiliate program allows WhatsApp group promotion and read its commission rules — I did not find these rules for Shopee or Mercado Livre **[gap]**.

### Gaps
- Sponsored posts, paid VIP groups, selling groups: no sourced data found.
- Credible earnings figures from named operators: none found.

---

## 6. Telegram for the same use (Brazil 2025-2026)

### Takeaway
Telegram channels remain a common second channel for Brazilian deal feeds, but I found no reliable Brazil-specific 2025-2026 audience data for deal channels. Vendor figures disagree.

### Cited Findings
- Brazil Telegram users: about 22M in 2025 (Statista, cited by a marketing guide); a Statista-based table gives 16 to 21M downloads for 2025 — [Brand24 guide, updated 21 May 2025](https://brand24.com/blog/pt/guia-de-marketing-do-telegram) **[snippet, vendor, figures not verified against Statista]**.
- A Mexican outlet says channels are growing for promotions in India and Brazil, with no numbers — [Expansión, 8 Apr 2026](https://expansion.mx/tecnologia/2026/04/08/telegram-es-una-maquina-de-marketing-que-conecta-hasta-con-200-000-personas) **[snippet, no data]**.
- Channels have no subscriber cap per marketing sources — [Telegram ads/guides](https://propellerads.com/blog/pt-br/marketing-de-afiliados-telegram/) **[snippet, vendor]**. Sizes of typical Brazilian deal channels: **not found**.

### Gaps
- Typical Brazilian deal-channel sizes and growth in 2025-2026: not found. A proper answer needs a Statista pull or channel directory data.

---

## Source list (read or searched)
- WhatsApp Business Messaging Policy (23 Sep 2026): https://whatsappbusiness.com/policy/
- WhatsApp Channels guidelines (16 Feb 2024): https://www.whatsapp.com/legal/channels-guidelines?lang=pt
- Canaltech group limit (20 Nov 2026): https://canaltech.com.br/apps/whatsapp-libera-grupos-com-quase-50-mais-pessoas-veja-o-novo-limite/
- Tecnoblog Reclame Aqui ban complaints (23 Sep 2026): https://tecnoblog.net/noticias/whatsapp-banido-reclamacoes-sobre-bloqueios-de-contas-sobem-152/
- Tecnoblog name-based bans (2019): https://tecnoblog.net/noticias/whatsapp-banindo-usuarios-grupos-nomes-suspeitos/
- Redireciona Zap (404): https://redirecionazap.com
- DivulgaNinja (vendor): https://www.divulganinja.com.br/blog/whatsapp-telegram-o-que-e-historia-funcionalidades-numeros-brasil/ (cites CNDL/SPC 2026 survey: 55% of consumers take part in WhatsApp groups for exclusive offers; sample and method not given)
- Other search snippets cited inline above.

## Summary of what is still open
1. Verify Redireciona Zap's existence and mechanics by reading its live join page (no sign-up), or ask the team which product they used.
2. Confirm the group and community limits on faq.whatsapp.com (not in my reads).
3. Get Whats.ly / Linkly / RedirectMais pricing from their pricing pages.
4. Ban rate data: none exists publicly; a proper estimate needs the team's own logs.
