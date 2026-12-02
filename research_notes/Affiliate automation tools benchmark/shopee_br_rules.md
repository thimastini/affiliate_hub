# Shopee Brazil affiliate program: rules on automation, spam and posting

Research date: 2026-12-02. Scope: Shopee Brazil affiliate program (affiliate.shopee.com.br).

## Source status

- **Primary (read, via a summarizing fetch, not verbatim):** "Programa de Afiliados da Shopee - Termos e Condições", https://help.shopee.com.br/portal/article/76443-Programa-de-Afiliados-da-Shopee---Termos-e-Condi%c3%a7%c3%b5es. Shown as "Última atualização em 17 de agosto de 2026". Section numbers below come from that fetch and should be checked against the page before anyone relies on them. The text was not read in full, so the absence of a rule is not proof it does not exist.
- **Primary (partial):** Help article on prohibited practices, https://help.shopee.com.br/portal/article/76443-... (same article as above, the commission-withholding list). Article dated 16 June 2026.
- **Not readable:** The Affiliate Open API developer terms. No official Brazil text was found.
- **Secondary (labeled, not official):** Third-party blogs and vendors (DivulgaNinja, Ecomobi, Apify actor docs, Involve Asia). Used only to flag where they conflict with the official text.

## Findings by topic

**Automated or scheduled posting, bots**
- Section 1.4(a): purchases by bots do not count as "Compra Concluída" ("não seja um usuário gerado por computador, incluindo robôs, spiders, scripts"). Source: Termos e Condições link above.
- Section 4.4(d): automated scraping of Shopee's materials is prohibited. Same source.
- Section 4.4(b): fraudulent use of SEO tools to create fake impressions, clicks or conversions is prohibited. Same source.
- No explicit rule on scheduled posting found in what was read. Shopee does not appear to ban scheduling per se, but the rules above apply to any automation.

**Spam and repetitive content**
- Section 4.4(j): prohibits sharing affiliate links "sem conteúdo relevante" or sending "conteúdo duplicado para a mesma audiência" (without relevant content, or duplicate content to the same audience). Same source.
- Section 4.4(i): prohibits "conteúdo aleatório e/ou irrelevante" (random or irrelevant content). Same source.
- Section 4.4(l): prohibits clickbait campaigns. Same source.
- No numeric posting-frequency limit was found in the official text. Numbers like "5-8 offers per day per WhatsApp group" come from DivulgaNinja's own advice, not from Shopee.

**WhatsApp / Telegram groups**
- Not mentioned in the official text as read. Closest rules: 4.4(e) (torrent and streaming sites banned), 4.4(k) (using other affiliates' social channels without consent). Same source.

**Paid ads on affiliate links**
- Section 4.4(o): prohibits "divulgar, promover ou utilizar Links de Afiliado em mídias pagas e/ou plataformas digitais de terceiros" (promoting or using affiliate links in paid media or third-party digital platforms). Same source.
- Section 4.4(c): restricts brand-keyword ads; "Shopee" and similar terms must be added as negative keywords. Same source.
- Section 4.4(a): advertising emails promoting Shopee without consent are prohibited. Same source.
- **Conflict to check:** Section 13.3 says affiliates may include links "em publicações impulsionadas ou promovidas em suas redes sociais" (boosted or promoted posts on their own social networks). This seems to contradict 4.4(o) for boosted social posts. The reading of which rule governs was not resolved.
- Help article (prohibited-practice list, dated 16 June 2026): keyword-bought ads on Google and social networks; links on "sites de conteúdo impróprio"; fraud or misuse of search engines for clicks or irregular purchases; promotional emails without written consent. Commission is not released if any of these occur. https://help.shopee.com.br/portal/article/76443-Programa-de-Afiliados-da-Shopee---Termos-e-Condi%c3%a7%c3%b5es

**Required disclosure**
- No explicit affiliate-disclosure requirement found in the text read. Section 4.3(c) requires compliance with CONAR's advertising code (Código Brasileiro de Autorregulamentação Publicitária). Same source.

**Self-purchase**
- Section 3.6(c): commissions can be reversed for orders placed through the affiliate's own links (compra própria). Section 3.6(e): purchases for resale are also covered. Same source.

**Link shorteners or redirects**
- No mention of link shorteners found.
- Section 4.5: bans ads that auto-redirect to the platform "sem ação do Usuário" and cookie stuffing. Section 4.3(d): bans links to other e-commerce platforms. Same source.

**Affiliate Open API**
- Not covered in the Termos e Condições as read.
- Developer terms not found. Secondary sources (Apify actor docs) say access requires application with manual review of about 5 to 15 days, and mention rate limit error 10030. Unverified, third-party.

**Product images and prices**
- Section 4.3(b): third-party IP, including image rights, requires authorization, "salvo se o Vendedor Participante ou o Afiliado tiver obtido previamente todas as autorizações". Same source.
- Section 2.2: modifying Shopee's materials without authorization is prohibited. Same source.
- Section 8.2(c)(ii): no "informações falsas, enganosas, fraudulentas ou potencialmente capazes de induzir consumidores a erro" (false or misleading information). Relevant to any price shown in a post. Same source.
- No explicit rule on displaying prices was found.

**Consequences**
- Section 3.6: Shopee may withhold or reverse commissions for cancelled, returned or refunded transactions. Section 5.2(IV): commissions may be withheld on suspected fraud. Same source.
- Section 3.3.3: commission rate is "conclusiva, final e vinculante" (final and binding). Same source.
- Section 2.3: Shopee may suspend, restrict or terminate participation. Section 5.2(V): termination "sem multas ou penalidades". Section 7.2: 7 days' notice for termination without cause; immediate termination for violations. Section 4.4 applies "sob pena de rescisão" (under penalty of termination), with no prior notice. Same source.

## Could not read or confirm

1. Verbatim text of the full Termos e Condições. Only a summary was obtained; quoted fragments come from the summarizing fetch and should be checked on the page.
2. Official Affiliate Open API terms for Brazil.
3. Whether the Brazil help center has separate articles on posting frequency or automation. The help-center index page returned no article list.
4. Footer link on affiliate.shopee.com.br to the T&C was not directly confirmed.
5. Section 13.3 vs 4.4(o) conflict on boosted posts.

## Recommended next steps

- Open https://help.shopee.com.br/portal/article/76443-Programa-de-Afiliados-da-Shopee---Termos-e-Condi%c3%a7%c3%b5es in a browser and verify sections 1.4(a), 4.4(j), 4.4(o), 13.3 and 3.6 word-for-word.
- Ask Shopee affiliate support whether scheduled posting through a tool is allowed, and whether boosted posts are allowed.
- Treat vendor frequency numbers (DivulgaNinja, Involve Asia) as unofficial.

## Verified on the live page (2 Dec 2026, read in a browser)

The URL slug says "Programa de Afiliados da Shopee - Termos e Condições", but the page is now titled "Programa de Marketing de Divulgação do Vendedor Participante - Termos e Condições" (last updated 17 Aug 2026). It is written to participating sellers, yet section 4.4 binds "o Afiliado" directly and section 13 grants affiliates rights, so it is the current text that governs affiliate links. Source: https://help.shopee.com.br/portal/4/article/76443

Checked word for word:
- 4.3(d): "O conteúdo não deverá conter links ou direcionamentos para plataformas de comércio eletrônico distintas da Shopee." It sits in 4.3 "Conteúdo", which speaks of content made for participating sellers, so whether it covers all affiliate posts is unclear. Conservative reading: never put a Mercado Livre or Amazon link in content that carries a Shopee link.
- 4.4(d): automated scraping of Shopee's IP (logos, key visuals, creative materials) is banned. The hub reads offers through the official Affiliate Open API, not by scraping.
- 4.4(j): affiliate links "sem conteúdo relevante" or duplicate content "para a mesma audiência" are banned. Repeating the same post to the same channel is the risk to watch.
- 4.4(o): no affiliate links in paid media or third-party digital platforms; 13.3 still allows them in boosted posts on one's own social networks. The two read as conflicting.
- 4.5: cookies only after a voluntary click on a visible link; auto-redirects and cookie stuffing banned. Counting clicks with a beacon while the link goes straight to Shopee stays within this.
- 2.2: no altering or derivative works of "materiais, conteúdos ou propriedades intelectuais da Shopee" without authorization. Product photos are the sellers', not Shopee's, but a video made from them is a derivative; 4.3(b) asks for authorization for third parties' images. Low but real risk.
- Nothing in the text bans scheduled posting or posting to Telegram/WhatsApp, and no posting-frequency limit is stated.
