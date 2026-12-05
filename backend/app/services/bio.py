"""The public link-in-bio page, written as static files for Caddy to serve read-only.

Security model (docs/10-bio-page-security.md): the page never talks to the hub. Every text and attribute
is escaped here, links and images must be https, and the page has no inline script or style, so the
strict CSP on the Caddy site holds. Only fixed file names are written, atomically.

Each person's items and page settings live in one JSON file on the server (data_dir/bio/<uid>.json),
kept up to date when posts go out or drafts change, so rendering the page reads no documents.
"""

import gzip
import hashlib
import json
import logging
import os
import re
import secrets
import shutil
import threading
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from html import escape
from pathlib import Path

from app.store import docs
from app.store.docs import FieldFilter

from app.config import get_settings
from app.services.copywriter import _short_name
from app.services.drafts import format_brl
from app.store import Db, catalog, posts
from app.store.records import Draft, Post, Product
from app.store.users import get_setting
from app.timeutil import as_utc, now_utc, to_sp

log = logging.getLogger(__name__)
ASSETS = Path(__file__).with_name("bio_assets")


def _asset(name: str) -> str:
    """An asset's URL path with its content's hash: Cloudflare and browsers keep assets for hours, so a changed
    file gets a new URL and shows at once."""
    return f"assets/{name}?v={hashlib.sha256((ASSETS / name).read_bytes()).hexdigest()[:10]}"
# Each platform's own page, so each keeps its own tracked links: Instagram at "/", video apps at "/video/".
PAGES = {"instagram": "index.html", "video": "video/index.html"}
BIO_CHANNELS = tuple(PAGES)
# The channels whose posts each page lists: copies made by hand ("instagram", "video") and automatic posts.
# "page": its own card for a draft that went out only elsewhere (services/links.page_card).
PAGE_CHANNELS = {"instagram": ("instagram", "page"), "video": ("video", "tiktok", "youtube")}
MAX_ITEMS = 100  # per page
MAX_AGE = timedelta(days=90)
NEW_FOR = timedelta(hours=48)
DEFAULTS = {
    "title": "Achadinhos",
    "subtitle": "Os achados que eu separei, cada um com o seu link.",
    "whatsapp_url": "",
    "telegram_url": "",
    "public_url": "https://achados.fiders.com.br",
}
# Who runs the page and the hub (the LGPD controller), named in the privacy policy and terms.
OWNER = "FID Game Studio"
CONTACT_EMAIL = "support@fiders.com.br"
FONTS = {"display.woff2": "bricolage-grotesque-latin-wght-normal-", "body.woff2": "figtree-latin-wght-normal-"}


@dataclass(frozen=True)
class Item:
    number: int
    name: str
    price: Decimal
    link: str
    image: str | None
    category: str
    added: datetime


def _https(url: str | None) -> str | None:
    """Only plain https URLs reach the page: no javascript:, data: or quotes to break out of an attribute."""
    if not url or not url.startswith("https://") or any(c in url for c in " \"'<>\\\n\r\t`"):
        return None
    return url


# --- the item list -------------------------------------------------------------------------------------

_locks: dict[str, threading.Lock] = defaultdict(threading.Lock)  # the scheduler and a request may both add items
_owner: dict[str, str] = {}


def items_path(uid: str) -> Path:
    return Path(get_settings().data_dir) / "bio" / f"{uid}.json"


def page_for(channel: str) -> str | None:
    return next((page for page, channels in PAGE_CHANNELS.items() if channel in channels), None)


def _item(post: Post, draft_override: Decimal | None) -> dict | None:
    """The card a post puts on its page, or None if it doesn't belong there."""
    page = page_for(post.channel)
    if page is None or not post.external_post_id or post.external_post_id.startswith("dry-run-") or not _https(post.link):
        return None  # simulated posts never went out
    return {"number": post.number, "page": page, "draft_id": post.draft_id, "product_id": post.product_id,
            "name": (post.headline or _short_name(post.title))[:90], "price": str(post.price or 0),
            "override": draft_override is not None, "link": post.link, "image": post.image_url,
            "category": post.category, "added": as_utc(post.published_at).isoformat()}


def _rebuild(db: Db) -> dict:
    """The list from the person's posts: only when the file is missing (first run, or a lost volume)."""
    found = posts.recent(db, [c for cs in PAGE_CHANNELS.values() for c in cs], MAX_ITEMS * len(PAGES))
    products = catalog.get_products(db, list({p.product_id for p in found if p.product_id}))
    entries = []
    for p in found:
        product = products.get(p.product_id)
        item = _item(p, None)
        if item and product and not product.excluded:
            entries.append(item)
    return {"config": {**DEFAULTS, **get_setting(db, "bio")}, "items": entries}


def _edit(db: Db, change) -> dict:
    """Read, change and write the person's list under their lock. A missing file is rebuilt first."""
    path = items_path(db.uid)
    with _locks[db.uid]:
        data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else _rebuild(db)
        change(data)
        newest = sorted(data["items"], key=lambda i: -i["number"])
        # Room for a few repeat posts of one draft; the page shows MAX_ITEMS after dedupe.
        data["items"] = [i for page in PAGES for i in [i for i in newest if i["page"] == page][:MAX_ITEMS * 2]]
        _write(path, json.dumps(data, ensure_ascii=False))
        return data


def add_post(db: Db, post: Post, draft: Draft | None = None) -> None:
    """Put a post on its page (copying again replaces the same number). Never raises."""
    item = _item(post, draft.price_override if draft else None)
    if item is None:
        return
    try:
        _edit(db, lambda d: d.update(items=[i for i in d["items"] if i["number"] != post.number] + [item]))
    except Exception:
        log.exception("could not add post %s to the link page list", post.number)


def update_draft(db: Db, draft: Draft, product: Product) -> None:
    """A draft's new headline or price, on the cards it already has."""
    from app.services.compose import price_and_date

    def change(d):
        for i in d["items"]:
            if i["draft_id"] == draft.id:
                i["name"] = (draft.headline or _short_name(product.title))[:90]
                i["price"], i["override"] = str(price_and_date(draft, product)[0]), draft.price_override is not None
    try:
        _edit(db, change)
    except Exception:  # the edit is saved; the page catches up on its next rebuild
        log.exception("could not update draft %s on the link page list", draft.id)


def refresh_prices(db: Db, products: dict[str, Product]) -> None:
    """Fresh prices from the product search; excluded products leave the page. Hand-set prices stay."""
    def change(d):
        keep = []
        for i in d["items"]:
            p = products.get(i["product_id"])
            if p is not None and p.excluded:
                continue
            if p is not None and p.price is not None and not i["override"]:
                i["price"] = str(p.price)
            keep.append(i)
        d["items"] = keep
    _edit(db, change)


def set_config(db: Db, cfg: dict) -> None:
    _edit(db, lambda d: d.update(config={**DEFAULTS, **cfg}))


def config(db: Db) -> dict:
    saved = get_setting(db, "bio")
    return {**DEFAULTS, **{k: v for k, v in saved.items() if k in DEFAULTS}}  # drops retired fields (owner, contact)


def items(data: dict, channel: str, now: datetime) -> list[Item]:
    out, seen = [], set()
    for i in sorted(data["items"], key=lambda i: -i["number"]):
        added = datetime.fromisoformat(i["added"])
        link = _https(i["link"])
        if i["page"] != channel or link is None or now - added > MAX_AGE or i["draft_id"] in seen:
            continue  # one card per product post: the newest link
        seen.add(i["draft_id"])
        out.append(Item(number=i["number"], name=i["name"], price=Decimal(i["price"]), link=link,
                        image=_https(i["image"]), category=i.get("category", ""), added=added))
        if len(out) == MAX_ITEMS:
            break
    return out


def page_owner(client: docs.Client) -> str | None:
    """The uid of the first allowed email: while there's one public page, it's theirs."""
    email = next((e.strip().lower() for e in get_settings().allowed_emails.split(",") if e.strip()), None)
    if email is None:
        return None
    if email not in _owner:  # remembered once found; a person who hasn't signed in yet is looked up again
        found = client.collection("users").where(filter=FieldFilter("email", "==", email)).limit(1).get()
        if not found:
            return None
        _owner[email] = found[0].id
    return _owner[email]


def _e(text: object) -> str:
    return escape(str(text), quote=True)


def _card(item: Item, now: datetime) -> str:
    link, image_url = _https(item.link), _https(item.image)  # checked again here: render trusts nothing
    if link is None:
        return ""
    whole, cents = format_brl(item.price).replace("R$ ", "").split(",")
    is_new = now - item.added < NEW_FOR
    image = (
        f'<img src="{_e(image_url)}" alt="" loading="lazy" decoding="async" width="96" height="96">'
        if image_url
        else '<span class="noimg" aria-hidden="true"></span>'
    )
    return (
        f'<li class="item" id="n{item.number}" data-n="{item.number}" data-q="{_e(item.name.lower())}" data-category="{_e(item.category)}">'
        f'<a href="{_e(link)}" rel="sponsored noopener" target="_blank">'
        f'<span class="pic">{image}</span>'
        f'<span class="body">'
        f'<span class="name">{_e(item.name)}</span>'
        f'<span class="meta"><span class="num">#{item.number}</span>{"<em>novo</em>" if is_new else ""}</span>'
        f'<span class="tag" aria-label="R$ {_e(whole)},{_e(cents)}"><small>R$</small>{_e(whole)}<sup>,{_e(cents)}</sup></span>'
        f"</span>"
        f'<span class="go" aria-hidden="true">Ver</span>'
        f"</a></li>"
    )


def _is_grabby(title: str) -> bool:
    """Grabby's own page (the @grabbybr channel) wears the claw; every other page is the affiliate's own."""
    return title.strip().casefold() == APP_NAME.casefold()


def _mark(title: str, base: str, size: int) -> str:
    """The page's header mark: the Grabby claw on Grabby's page, otherwise the affiliate's initial on the yellow tag."""
    if _is_grabby(title):
        return f'<img class="mono claw" src="{base}{_asset("grabby.svg")}" alt="" width="{size}" height="{size}">'
    return f'<span class="mono" aria-hidden="true">{_e((title.strip()[:1] or "A").upper())}</span>'


def _icon(title: str) -> str:
    return "grabby.svg" if _is_grabby(title) else "icon.svg"


def render(cfg: dict, channel: str, entries: list[Item], now: datetime) -> str:
    title, subtitle = cfg["title"], cfg["subtitle"]
    groups = "".join(
        f'<a class="group" href="{_e(url)}" rel="noopener" target="_blank">{label}</a>'
        for label, url in (("Grupo no WhatsApp", _https(cfg["whatsapp_url"])), ("Canal no Telegram", _https(cfg["telegram_url"])))
        if url
    )
    names = sorted({i.category for i in entries if i.category})
    chips = (
        '<div class="chips" role="group" aria-label="Filtrar por tipo" hidden>'
        '<button type="button" aria-pressed="true" data-category="">Tudo</button>'
        + "".join(f'<button type="button" aria-pressed="false" data-category="{_e(n)}">{_e(n)}</button>' for n in names)
        + "</div>"
        if len(names) > 1
        else ""
    )
    cards = "".join(_card(i, now) for i in entries)
    empty_all = (
        '<p class="empty">Nenhum achado por enquanto. Os próximos aparecem aqui assim que forem postados.</p>' if not entries else ""
    )
    updated = to_sp(now).strftime("%d/%m às %H:%M")
    base = "../" if "/" in PAGES[channel] else ""
    return f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{_e(title)}: achados com link</title>
<meta name="description" content="{_e(subtitle)}">
<meta name="color-scheme" content="dark light">
<meta name="theme-color" content="#140c22" media="(prefers-color-scheme: dark)">
<meta name="theme-color" content="#f4f0f6" media="(prefers-color-scheme: light)">
<meta name="referrer" content="strict-origin-when-cross-origin">
<meta property="og:title" content="{_e(title)}">
<meta property="og:description" content="{_e(subtitle)}">
<link rel="icon" href="{base}assets/{_icon(title)}" type="image/svg+xml">
<link rel="preload" href="{base}assets/display.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{base}{_asset("bio.css")}">
<script src="{base}{_asset("bio.js")}" defer></script>
</head>
<body>
<main class="page">
<div class="side">
<header class="top">
{_mark(title, base, 64)}
<h1>{_e(title)}</h1>
<p class="sub">{_e(subtitle)}</p>
<p class="disc">Contém links de afiliado #publi</p>
{f'<nav class="groups" aria-label="Meus grupos">{groups}</nav>' if groups else ""}
</header>
<form class="find" role="search" action="#" autocomplete="off">
<label for="q">Procurar achado</label>
<div class="field"><svg aria-hidden="true" viewBox="0 0 24 24" width="20" height="20"><circle cx="11" cy="11" r="7" fill="none" stroke="currentColor" stroke-width="2.2"/><path d="m20 20-3.5-3.5" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg><input id="q" name="q" type="search" inputmode="search" placeholder="Nome ou número, ex.: gaveta" enterkeyhint="search"></div>
<p class="hint">Mais novos primeiro.</p>
</form>
{chips}
</div>
<div class="results">
<p class="none" hidden>Nenhum achado com esse nome ou número.</p>
{empty_all}
<ol class="list">{cards}</ol>
</div>
<footer>
<p>Links de afiliado: se você comprar, posso ganhar uma comissão, sem custo extra. O preço final é o da loja.</p>
<p>Atualizado em {_e(updated)}. <a href="{base}privacidade/">Privacidade</a> · <a href="{base}termos/">Termos</a></p>
</footer>
</main>
</body>
</html>
"""


APP_NAME = "Grabby"
# The name the app is registered under at Pinterest, Meta, TikTok and Google, so reviewers can match it.
PLATFORM_APP_NAME = "Grabby App"


def _contact() -> tuple[str, str]:
    """How to reach the owner, in Portuguese and English."""
    link = f'<a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>'
    return f"pelo e-mail {link}", f"by e-mail at {link}"


# Language tabs: plain links, so they work under the page's strict CSP (no scripts); CSS shows one section at a
# time (bio.css, .legal:has(#en:target)) and /privacidade/#en opens English directly.
TABS = """<nav class="lang-tabs" aria-label="Idioma / Language">
<a href="#pt" class="tab-pt" hreflang="pt-BR">Português</a>
<a href="#en" class="tab-en" hreflang="en" lang="en">English</a>
</nav>"""


def _slug(text: str) -> str:
    plain = unicodedata.normalize("NFKD", re.sub(r"<[^>]+>|&[a-z]+;", "", text)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")


def _with_index(body: str) -> str:
    """Gives each section heading an anchor and puts an index of them beside the text (shown on wide screens)."""

    def section(m: re.Match) -> str:
        lang, attrs, inner = m.group(1), m.group(2), m.group(3)
        heads = []

        def anchor(h: re.Match) -> str:
            hid = f"{lang}-{_slug(h.group(1))}"
            heads.append((hid, h.group(1)))
            return f'<h2 id="{hid}">{h.group(1)}</h2>'

        inner = re.sub(r"<h2>(.*?)</h2>", anchor, inner)
        label = "On this page" if lang == "en" else "Nesta página"
        links = "".join(f'<li><a href="#{hid}">{text}</a></li>' for hid, text in heads)
        index = f'<nav class="index" aria-label="{label}"><p>{label}</p><ol>{links}</ol></nav>' if heads else ""
        return f'<section id="{lang}"{attrs}><div class="sheet">{index}<div class="doc">{inner}</div></div></section>'

    return re.sub(r'<section id="(pt|en)"([^>]*)>(.*?)</section>', section, body, flags=re.S)


def _covers(title: str, sep: str) -> str:
    """Who a legal page covers: the deals page and the app, named once when they share the name."""
    return title if title == APP_NAME else f"{title} {sep} {APP_NAME}"


def _legal_page(kind: str, title: str, body: str) -> str:
    return f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{kind}: {title}</title>
<meta name="color-scheme" content="dark light">
<link rel="icon" href="../assets/{_icon(title)}" type="image/svg+xml">
<link rel="stylesheet" href="../{_asset("bio.css")}">
</head>
<body>
<main class="legal">
<header class="legal-top">
<a class="brand" href="../">{_mark(title, "../", 30)}{title}</a>
<a class="back" href="../">Ver os achados</a>
</header>
{TABS}
{_with_index(body)}
</main>
</body>
</html>
"""


def render_privacy(cfg: dict, now: datetime) -> str:
    """Privacy policy for the link page and for the hub app, whose platform apps (Pinterest, TikTok, Meta,
    Google) require a public policy that describes them."""
    title = _e(cfg["title"])
    owner = _e(OWNER)
    contact, contact_en = _contact()
    updated = to_sp(now).strftime("%d/%m/%Y")
    updated_en = to_sp(now).strftime("%Y-%m-%d")
    return _legal_page("Política de privacidade", title, f"""<section id="pt">
<h1>Política de privacidade</h1>
<p class="sub">{_covers(title, "e")}. Atualizada em {updated}.</p>
<aside class="tag-summary" aria-labelledby="resumo-pt">
<h2 id="resumo-pt">Em resumo</h2>
<ul>
<li>A página de achadinhos não pede nem guarda dados pessoais.</li>
<li>No app, nada é publicado sem a sua aprovação, post por post.</li>
<li>Você conecta só as suas próprias contas, e nunca vemos a sua senha.</li>
<li>Não vendemos dados. Desconectar apaga o acesso na hora.</li>
<li>Dúvidas: <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a></li>
</ul>
</aside>
<h2>Quem é o responsável</h2>
<p>A página de achadinhos ({title}) e o app {APP_NAME} são mantidos por {owner}, responsável (controlador) pelos dados tratados aqui, nos termos da Lei Geral de Proteção de Dados (Lei 13.709/2018, LGPD). Nas plataformas conectadas, o app aparece como {PLATFORM_APP_NAME}.</p>

<h2>Na página de achadinhos</h2>
<p>Ela reúne produtos que indicamos, cada um com um link de afiliado. Quando você compra por um desses links, a loja pode nos pagar uma comissão, sem custo extra para você.</p>
<p>Nenhum dado pessoal é pedido ou guardado por esta página: não há cadastro, formulário, cookies nem ferramentas de análise ou rastreamento de terceiros. A página só conta os cliques em cada achado: ao clicar, ela envia ao próprio site apenas o número do achado, e esse registro não guarda IP, cookie nem nada que identifique você. Ao abrir a página, o servidor e o serviço de proteção e entrega que ele usa (Cloudflare) registram dados técnicos da visita, como endereço IP, data e hora e tipo de navegador. Esses registros servem apenas para segurança e prevenção de abuso (base legal: legítimo interesse, art. 7º, IX da LGPD) e são guardados por tempo limitado.</p>
<p>As fotos dos produtos são carregadas dos servidores da loja (como a Shopee), que recebe dados técnicos da sua conexão para exibi-las. Ao clicar em um achado, você vai para o site ou aplicativo da loja, que usa cookies próprios para identificar a compra feita pelo link de afiliado. A partir daí vale a política de privacidade da loja.</p>

<h2>No app {APP_NAME}</h2>
<p>O {APP_NAME} é a ferramenta em que criadores de conteúdo preparam e publicam os próprios posts de achadinhos. Ele sugere produtos, escreve rascunhos de texto com ajuda de IA e, depois que a pessoa revisa e aprova cada post, publica esse post nas contas dela que ela mesma conectou. Nada é publicado sem a aprovação da pessoa.</p>
<p><strong>Login.</strong> Você entra com a sua conta Google (pelo Firebase Authentication, do Google). Recebemos seu nome, seu e-mail e o identificador da conta, usados só para abrir a sua conta no app e manter seus dados separados dos de outras pessoas.</p>
<p><strong>O que você cria no app.</strong> Seus rascunhos, textos, ajustes, fotos e vídeos enviados e o histórico de publicações ficam no nosso servidor. Para escrever um rascunho, enviamos a modelos de IA (pelo OpenRouter) apenas os dados do produto, como nome, preço e avaliações, e nunca dados pessoais.</p>

<h2>Contas que você conecta</h2>
<p>Cada pessoa conecta só as próprias contas. Nas redes sociais, isso é feito na tela oficial de autorização de cada plataforma, e o app nunca vê a sua senha. Guardamos as chaves de acesso que você nos dá ou que a plataforma entrega, sem nunca exibi-las, e usamos cada conta só para o que está abaixo:</p>
<ul>
<li><strong>Shopee (programa de afiliados):</strong> o ID e a chave do seu app de afiliado, que você cola no app. Servem para buscar ofertas, criar os seus links de afiliado e mostrar as suas comissões.</li>
<li><strong>Telegram:</strong> o canal que você informa. O bot do app publica nele os posts que você aprovou.</li>
<li><strong>Pinterest:</strong> ver o nome da sua conta e as suas pastas, para você escolher onde os pins vão, e criar nessa pasta os pins que você aprovou. Guardamos só a pasta escolhida e os identificadores dos pins criados.</li>
<li><strong>Instagram e Facebook</strong> (um login da Meta): identificar a conta profissional do Instagram e a Página do Facebook que você escolheu no login e publicar nelas os posts que você aprovou.</li>
<li><strong>Threads:</strong> identificar o seu perfil e publicar nele os posts que você aprovou.</li>
<li><strong>TikTok:</strong> identificar a sua conta e enviar o vídeo ou as fotos que você aprovou, como rascunho no app ou como post privado.</li>
<li><strong>YouTube:</strong> o app usa os Serviços de API do YouTube (YouTube API Services) para mostrar o nome do seu canal e publicar nele os vídeos que você aprovou. O Google trata esses dados conforme a <a href="https://policies.google.com/privacy">Política de Privacidade do Google</a>.</li>
</ul>
<p>De cada conta guardamos só as chaves de acesso e os identificadores necessários para publicar. Nomes de conta, de canal e de pasta são lidos da plataforma quando você abre os Ajustes, e não ficam guardados. Não lemos, guardamos nem usamos outros dados dessas contas, como seguidores, mensagens, estatísticas ou posts de outras pessoas.</p>

<h2>Como remover o acesso e apagar seus dados</h2>
<p>Em Ajustes → Integrações, o botão Desconectar apaga na hora as chaves de acesso daquela conta e, no Google (YouTube), TikTok e Meta, também cancela o acesso na própria plataforma. Você também pode revogar o acesso nas configurações de cada plataforma. No Pinterest, o Desconectar apaga o acesso no app, e você pode revogá-lo em Configurações → Segurança → Logins em apps. Para o YouTube e o login com Google, use a <a href="https://security.google.com/settings/security/permissions">página de permissões da sua conta Google</a>.</p>
<p>Para apagar a sua conta e todos os seus dados, use Ajustes → Sua conta → Apagar minha conta: tudo é apagado na hora. Se preferir, escreva {contact}; apagamos em até 7 dias e confirmamos por e-mail.</p>
<p><strong>Por quanto tempo guardamos.</strong> Rascunhos recusados ou vencidos são apagados depois de 90 dias. Registros de rotinas e de uso de IA são apagados depois de 30 dias. Cópias públicas de fotos e vídeos, que as plataformas baixam para publicar, são apagadas depois de 2 dias. O restante fica enquanto você usa o app.</p>

<h2>Compartilhamento</h2>
<p>Não vendemos dados e não os usamos para publicidade. Eles passam só pelos provedores que mantêm o serviço no ar (Google Firebase, só para o login, hospedagem, Cloudflare e, no caso dos dados de produto, OpenRouter) e pelas plataformas que você mesmo conectou, que recebem apenas os posts que você aprovou.</p>
<h2>Seus direitos</h2>
<p>Pela LGPD (art. 18), você pode pedir confirmação de que tratamos dados seus, acesso, correção, anonimização ou exclusão, e informações sobre compartilhamento. Para isso, fale conosco {contact}.</p>
<h2>Mudanças nesta política</h2>
<p>Se esta política mudar, a nova versão será publicada aqui, com a data de atualização no topo.</p>

</section>

<section id="en" lang="en">
<h1>Privacy policy</h1>
<p class="sub">{_covers(title, "and")}. Updated {updated_en}.</p>
<aside class="tag-summary" aria-labelledby="summary-en">
<h2 id="summary-en">In short</h2>
<ul>
<li>The deals page asks for and stores no personal data.</li>
<li>In the app, nothing is published without your approval, post by post.</li>
<li>You connect only your own accounts, and we never see your password.</li>
<li>We never sell data. Disconnecting removes access immediately.</li>
<li>Questions: <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a></li>
</ul>
</aside>
<h2>Who we are</h2>
<p>The deals page ({title}) and the {APP_NAME} app are run by {owner}, the data controller under Brazil's data protection law (LGPD, Law 13.709/2018). On connected platforms the app appears as {PLATFORM_APP_NAME}.</p>

<h2>The deals page</h2>
<p>It lists products we recommend, each with an affiliate link. If you buy through one, the store may pay us a commission at no extra cost to you.</p>
<p>The page asks for and stores no personal data: no sign-up, forms, cookies, or third-party analytics or tracking. It only counts clicks on each deal: a click sends the deal's number to this same site, and that record keeps no IP, cookie or anything that identifies you. Our server and Cloudflare, which protects and delivers it, log technical visit data such as IP address, time and browser, for security and abuse prevention only, and keep it for a limited time. Product photos load from the store's servers (such as Shopee). Clicking a deal takes you to the store, whose own cookies and privacy policy apply from there.</p>

<h2>The {APP_NAME} app</h2>
<p>{APP_NAME} is where content creators prepare and publish their own product-deal posts. It suggests products, drafts post copy with AI, and publishes a post to the creator's own connected accounts only after the creator reviews and approves that post. Nothing is published without the creator's approval.</p>
<p><strong>Sign-in.</strong> You sign in with Google (Firebase Authentication). We receive your name, e-mail and account ID, used only to run your account and keep your data separate from other people's.</p>
<p><strong>What you create.</strong> Your drafts, copy, settings, uploaded photos and videos and your publishing history are stored on our server. To draft copy we send AI models (via OpenRouter) only product data such as name, price and ratings, never personal data.</p>

<h2>Accounts you connect</h2>
<p>Each creator connects only their own accounts. Social accounts are connected through each platform's official authorization screen, so the app never sees your password. We store the access keys you give us or the platform issues, never display them, and use each account only for the following:</p>
<ul>
<li><strong>Shopee (affiliate program):</strong> the ID and key of your affiliate app, which you paste into the app. They are used to find deals, create your affiliate links and show your commissions.</li>
<li><strong>Telegram:</strong> the channel you name. The app's bot posts there the posts you approved.</li>
<li><strong>Pinterest:</strong> see your account name and your boards, so you can pick where Pins go, and create on that board the Pins you approved. We keep only the chosen board and the IDs of the Pins created.</li>
<li><strong>Instagram and Facebook</strong> (one Meta login): identify the Instagram professional account and the Facebook Page you picked in the login, and publish there the posts you approved.</li>
<li><strong>Threads:</strong> identify your profile and publish there the posts you approved.</li>
<li><strong>TikTok:</strong> identify your account and send the video or photos you approved, as a draft in the app or as a private post.</li>
<li><strong>YouTube:</strong> the app uses YouTube API Services to show your channel name and publish there the videos you approved. Google handles this data under the <a href="https://policies.google.com/privacy">Google Privacy Policy</a>.</li>
</ul>
<p>From each account we keep only the access keys and the IDs needed to publish. Account, channel and board names are read from the platform when you open Ajustes, and are not stored. We do not read, store or use any other data from these accounts, such as followers, messages, analytics or other people's posts.</p>

<h2>Removing access and deleting your data</h2>
<p>In Ajustes → Integrações, the Desconectar (disconnect) button deletes that account's access keys immediately and, for Google (YouTube), TikTok and Meta, also revokes the access at the platform. You can also revoke access in each platform's settings. For Pinterest, Desconectar deletes the access in the app, and you can revoke it in Settings → Security → Apps logins. For YouTube and Google sign-in, use your <a href="https://security.google.com/settings/security/permissions">Google Account permissions page</a>.</p>
<p>To delete your account and all your data, use Ajustes → Sua conta → Apagar minha conta: everything is deleted immediately. Or write to us {contact_en}; we delete it within 7 days and confirm by e-mail.</p>
<p><strong>How long we keep data.</strong> Rejected or expired drafts are deleted after 90 days, job and AI logs after 30 days, and public copies of photos and videos, which platforms download to publish, after 2 days. The rest is kept while you use the app.</p>

<h2>Sharing</h2>
<p>We never sell data or use it for advertising. Data passes only through the providers that run the service (Google Firebase, for sign-in only, hosting, Cloudflare, and OpenRouter for product data) and through the platforms you connected, which receive only the posts you approved.</p>
<h2>Your rights</h2>
<p>Under the LGPD (art. 18) you may ask us to confirm whether we process your data, and for access, correction, anonymization or deletion, and information about sharing. Contact us {contact_en}.</p>
<h2>Changes</h2>
<p>If this policy changes, the new version is published here with the update date at the top.</p>
</section>""")


def render_terms(cfg: dict, now: datetime) -> str:
    """Terms of use for the link page and the hub app, linked from the page and from the platform app forms."""
    title = _e(cfg["title"])
    owner = _e(OWNER)
    contact, contact_en = _contact()
    updated = to_sp(now).strftime("%d/%m/%Y")
    updated_en = to_sp(now).strftime("%Y-%m-%d")
    return _legal_page("Termos de uso", title, f"""<section id="pt">
<h1>Termos de uso</h1>
<p class="sub">{_covers(title, "e")}. Atualizados em {updated}.</p>
<aside class="tag-summary" aria-labelledby="resumo-pt">
<h2 id="resumo-pt">Em resumo</h2>
<ul>
<li>Os links são de afiliado: a loja pode nos pagar comissão, sem custo extra para você.</li>
<li>Compra, entrega, trocas e preços são com a loja.</li>
<li>No app, você aprova cada post e responde pelo que publica nas suas contas.</li>
<li>Todo post leva #publi. Nada de spam ou publicação em massa.</li>
</ul>
</aside>

<h2>A página de achadinhos</h2>
<p>Uma lista de produtos indicados por {owner}, publicada também em contas em redes sociais. Usar a página é gratuito e não exige cadastro.</p>
<p>Os links levam à loja (como a Shopee) e são links de afiliado: se você comprar, a loja pode nos pagar uma comissão, sem custo extra para você. A compra, a entrega, as trocas e o pagamento são feitos diretamente com a loja, sob os termos dela. Preços, cupons e estoque são definidos pela loja e podem mudar a qualquer momento; vale o que aparece na loja na hora da compra.</p>
<p>Indicamos produtos de boa-fé, mas não somos vendedores nem fabricantes e não respondemos pelo produto, pela entrega ou pelo atendimento da loja. Imagens de produtos pertencem às lojas e marcas.</p>

<h2>O app {APP_NAME}</h2>
<p>O {APP_NAME} ajuda criadores de conteúdo a preparar e publicar os próprios posts de achadinhos. Podemos suspender ou encerrar o acesso de quem descumprir estes termos ou as regras das plataformas.</p>
<ul>
<li><strong>Você aprova cada post.</strong> O app sugere produtos e escreve rascunhos com ajuda de IA, mas só publica um post depois que você o revisa e aprova, no horário que você escolheu. Revise os textos: textos de IA podem ter erros.</li>
<li><strong>Suas contas, suas publicações.</strong> Você conecta só contas que são suas (Shopee, Telegram, Pinterest, Instagram, Facebook, Threads, TikTok, YouTube) e responde pelo que publica nelas.</li>
<li><strong>Regras das plataformas.</strong> Ao conectar uma conta, você continua sujeito aos termos daquela plataforma, como os <a href="https://policy.pinterest.com/pt-br/terms-of-service">do Pinterest</a>, <a href="https://www.facebook.com/legal/terms">da Meta</a>, <a href="https://www.tiktok.com/legal/page/row/terms-of-service/pt-BR">do TikTok</a> e <a href="https://www.youtube.com/t/terms">do YouTube</a>. Ao conectar o YouTube, você concorda com os Termos de Serviço do YouTube. Cada post é identificado como publicidade (#publi) e leva o seu próprio link de afiliado. Não use o app para spam, conteúdo enganoso ou publicações em massa.</li>
<li><strong>Desconectar.</strong> Você pode desconectar qualquer conta a qualquer momento em Ajustes → Integrações.</li>
<li><strong>Sem garantia.</strong> O app é oferecido como está, sem garantia de funcionamento contínuo. As plataformas podem mudar ou limitar o acesso a qualquer momento.</li>
</ul>

<h2>Privacidade</h2>
<p>Como tratamos dados está na <a href="../privacidade/">política de privacidade</a>.</p>
<h2>Contato e mudanças</h2>
<p>Fale conosco {contact}. Se estes termos mudarem, a nova versão será publicada aqui, com a data de atualização no topo. Vale a lei brasileira.</p>

</section>

<section id="en" lang="en">
<h1>Terms of use</h1>
<p class="sub">{_covers(title, "and")}. Updated {updated_en}.</p>
<aside class="tag-summary" aria-labelledby="summary-en">
<h2 id="summary-en">In short</h2>
<ul>
<li>Links are affiliate links: the store may pay us a commission at no extra cost to you.</li>
<li>Purchases, delivery, returns and prices are handled by the store.</li>
<li>In the app, you approve each post and are responsible for what you publish on your accounts.</li>
<li>Every post is marked #publi. No spam or bulk posting.</li>
</ul>
</aside>
<p><strong>Deals page.</strong> A free list of products recommended by {owner}, with affiliate links: if you buy, the store may pay us a commission at no extra cost to you. Purchases, delivery, returns and prices are handled by the store under its own terms. We are not the seller or maker of any product.</p>
<p><strong>{APP_NAME}</strong> helps content creators prepare and publish their own product-deal posts. We may suspend or end access for anyone who breaks these terms or a platform's rules.</p>
<ul>
<li>The app suggests products and drafts copy with AI, but it publishes a post only after you review and approve each post, at the time you chose. Review the copy; AI text can contain mistakes.</li>
<li>Connect only accounts you own (Shopee, Telegram, Pinterest, Instagram, Facebook, Threads, TikTok, YouTube). You are responsible for what you publish.</li>
<li>Connecting an account keeps you bound by that platform's terms, such as <a href="https://policy.pinterest.com/en/terms-of-service">Pinterest's</a>, <a href="https://www.facebook.com/legal/terms">Meta's</a>, <a href="https://www.tiktok.com/legal/page/row/terms-of-service/en">TikTok's</a> and <a href="https://www.youtube.com/t/terms">YouTube's</a>. By connecting YouTube, you agree to be bound by the YouTube Terms of Service. Every post is marked as an ad (#publi) and carries your own affiliate link. Do not use the app for spam, misleading content or bulk posting.</li>
<li>You can disconnect any account at any time in Ajustes → Integrações.</li>
<li>The app is provided as is, without warranty; platforms may change or limit access at any time.</li>
</ul>
<p>How we handle data is in the <a href="../privacidade/#en">privacy policy</a>. Contact us {contact_en}. Brazilian law applies.</p>
</section>""")


NETWORKS = ("Telegram", "Pinterest", "Instagram", "Facebook", "Threads", "TikTok", "YouTube")
JOIN_SUBJECT = "Quero usar o Grabby"
# The claw without its cable (the page draws the cable from the top edge): knuckle, ring and ball from the symbol.
CLAW = (
    '<svg class="claw" viewBox="0 56 256 172" aria-hidden="true">'
    '<path fill="#fff" d="M113 62h30a9 9 0 0 1 9 9v8a9 9 0 0 1 -9 9h-30a9 9 0 0 1 -9 -9v-8a9 9 0 0 1 9 -9Z"/>'
    '<path fill="#fff" d="M90.91 225.75A79 79 0 1 1 165.09 225.75A12 12 0 0 1 153.82 204.56A55 55 0 1 0 102.18 204.56'
    'A12 12 0 0 1 90.91 225.75Z"/><circle fill="#FFC93C" cx="128" cy="164" r="30"/></svg>'
)


def render_affiliates(cfg: dict) -> str:
    """Grabby para afiliados: the public page where affiliates learn what Grabby does and ask to join. It's
    Grabby's own page whatever the owner's link page is called, and it never links the hub (tailnet-only)."""
    join = f"mailto:{CONTACT_EMAIL}?subject={JOIN_SUBJECT.replace(' ', '%20')}"
    proof = "O @grabbybr é feito com o Grabby."
    if _is_grabby(cfg["title"]):
        proof += ' <a href="../">Ver os achados</a>'
    names = "".join(f"<li>{n}</li>" for n in NETWORKS)
    return f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Grabby para afiliados: a gente garimpa, você publica</title>
<meta name="description" content="Para afiliados da Shopee: o Grabby encontra ofertas, escreve os posts com o seu link e publica nas suas redes depois que você aprova.">
<meta name="theme-color" content="#1E1033">
<meta name="color-scheme" content="dark">
<meta name="referrer" content="strict-origin-when-cross-origin">
<meta property="og:title" content="Grabby para afiliados">
<meta property="og:description" content="A gente garimpa, você publica.">
<link rel="icon" href="../assets/grabby.svg" type="image/svg+xml">
<link rel="preload" href="../assets/display.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="../{_asset("afiliados.css")}">
</head>
<body>
<header class="bar">
<img class="lockup" src="../{_asset("grabby-afiliados.svg")}" alt="Grabby para afiliados" width="273" height="52">
<a class="bar-join" href="{join}">Pedir acesso</a>
</header>
<main>
<section class="hero">
<div class="pitch">
<h1>A gente garimpa, você publica.</h1>
<p class="lede">Para afiliados da Shopee. O Grabby encontra ofertas boas em todas as categorias, escreve os posts com o seu link de afiliado e publica nas suas redes depois que você aprova.</p>
<a class="join" href="{join}">Pedir acesso por e-mail</a>
</div>
<div class="art">
<span class="cable" aria-hidden="true"></span>
{CLAW}
<figure class="post" role="img" aria-label="Exemplo de post pronto: garrafa térmica de 1 litro por R$ 39,90, com texto, link de afiliado e #publi, esperando aprovação para Telegram, Instagram e Pinterest.">
<figcaption>Exemplo de post pronto</figcaption>
<div class="post-head"><span class="post-name">Garrafa térmica 1 L, aço inox</span><span class="price"><small>R$</small>39<small>,90</small></span></div>
<p class="post-text">Garrafa térmica de 1 L em aço inox, com tampa que trava ☕<br>De R$ 69,90 por R$ 39,90<br>Pegou? <span class="post-link">s.shopee.com.br/seu-link</span><br>#publi</p>
<p class="post-to">Vai para Telegram, Instagram e Pinterest</p>
<div class="post-actions"><span class="approve">Aprovar</span><span class="edit">Editar</span></div>
</figure>
</div>
</section>

<section class="steps" aria-labelledby="como">
<h2 id="como">Como funciona</h2>
<ol>
<li><h3>O Grabby garimpa</h3><p>Busca ofertas da Shopee nas categorias que você escolher e fica só com produtos bem avaliados e que já venderam. Ordena por nota, vendas, desconto e comissão.</p></li>
<li><h3>Escreve o post</h3><p>Para cada achado, um texto no tom de cada rede, com foto, preço, o seu link de afiliado e #publi.</p></li>
<li><h3>Você aprova</h3><p>Leia, edite ou descarte. Nada é publicado sem o seu ok.</p></li>
<li><h3>Publica</h3><p>Nos horários que você definir, o post sai nas redes que você conectou.</p></li>
</ol>
</section>

<section class="networks" aria-labelledby="redes">
<h2 id="redes">Nas redes que você já usa</h2>
<ul class="names">{names}</ul>
<p class="note">Cada post sai no formato da rede. No TikTok, ele chega como rascunho ou post privado para você revisar no app. Algumas plataformas ainda não liberaram o Grabby para todas as contas: quando você pedir acesso, dizemos quais já funcionam para a sua.</p>
</section>

<section class="linkpage" aria-labelledby="pagina">
<div class="linkpage-text">
<h2 id="pagina">Sua página de achadinhos</h2>
<p>Uma página com os seus achados, cada um com o seu link. Coloque na bio: quem viu o post acha o produto pelo nome ou pelo número. Ela leva o seu nome, não o do Grabby.</p>
<p>Estamos liberando a página aos poucos: quando você pedir acesso, dizemos se ela já vale para a sua conta.</p>
</div>
<div class="mini" role="img" aria-label="Exemplo de página de achadinhos com três produtos numerados e seus preços.">
<p class="mini-top"><span class="mini-tag">S</span>Seus achadinhos</p>
<ol>
<li><span class="mini-n">12</span><span class="mini-name">Garrafa térmica 1 L</span><span class="mini-price">R$ 39,90</span></li>
<li><span class="mini-n">11</span><span class="mini-name">Organizador de gaveta</span><span class="mini-price">R$ 24,90</span></li>
<li><span class="mini-n">10</span><span class="mini-name">Fone sem fio</span><span class="mini-price">R$ 89,90</span></li>
</ol>
</div>
</section>

<section class="nots" aria-labelledby="nao">
<h2 id="nao">O que o Grabby não faz</h2>
<ul>
<li><strong>Não promete ganhos.</strong> A comissão depende das suas vendas e das regras da Shopee.</li>
<li><strong>Não publica sem você.</strong> Cada post espera a sua aprovação.</li>
<li><strong>Não esconde a publicidade.</strong> Todo post leva #publi ou “link de afiliado”.</li>
<li><strong>Não é da Shopee.</strong> O Grabby é independente e usa o seu próprio link do programa de afiliados.</li>
</ul>
</section>

<section class="ask" id="entrar" aria-labelledby="pedir">
<h2 id="pedir">Quer usar o Grabby?</h2>
<p>Você precisa ser afiliado da Shopee. Mande um e-mail e respondemos com os próximos passos.</p>
<a class="join" href="{join}">Pedir acesso por e-mail</a>
<p class="proof">{proof}</p>
</section>
</main>
<footer class="foot">
<p>Grabby é mantido por {_e(OWNER)}. Fale conosco em <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>.</p>
<p><a href="../privacidade/">Privacidade</a> <a href="../termos/">Termos</a></p>
</footer>
</body>
</html>
"""


def _write(path: Path, data: str | bytes) -> None:
    """Atomic: the page is never half-written while Caddy serves it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_bytes(data.encode("utf-8") if isinstance(data, str) else data)
    os.replace(tmp, path)


def publish(data: dict, out_dir: Path, static_dir: Path | None = None, now: datetime | None = None) -> dict[str, int]:
    now = now or now_utc()
    cfg = {**DEFAULTS, **data["config"]}
    for name in ("bio.css", "bio.js", "icon.svg", "grabby.svg", "afiliados.css", "grabby-afiliados.svg"):
        _write(out_dir / "assets" / name, (ASSETS / name).read_bytes())
    fonts = static_dir / "assets" if static_dir else None
    for target, prefix in FONTS.items():
        found = sorted(fonts.glob(f"{prefix}*.woff2")) if fonts and fonts.is_dir() else []
        if found and not (out_dir / "assets" / target).exists():
            shutil.copyfile(found[0], out_dir / "assets" / target)
    _write(out_dir / "privacidade" / "index.html", render_privacy(cfg, now))
    _write(out_dir / "termos" / "index.html", render_terms(cfg, now))
    _write(out_dir / "afiliados" / "index.html", render_affiliates(cfg))
    counts = {}
    for channel, page in PAGES.items():
        entries = items(data, channel, now)
        _write(out_dir / page, render(cfg, channel, entries, now))
        counts[channel] = len(entries)
    return counts


PHOTO_DIR = "m"  # public photo copies for platforms that download images by URL (TikTok photo posts)
PHOTO_TTL = timedelta(days=2)  # TikTok fetches them right away; old copies are removed


def public_photo(db: Db, path: Path) -> str | None:
    """Copy one of the owner's photos to the public link page under a random name and return its URL.

    TikTok photo posts only accept image URLs from a domain verified in the TikTok app (verify
    achados.fiders.com.br there). None when the link page folder isn't set up.
    """
    settings = get_settings()
    if not settings.bio_dir:
        return None
    folder = Path(settings.bio_dir) / PHOTO_DIR
    folder.mkdir(parents=True, exist_ok=True)
    cutoff = (now_utc() - PHOTO_TTL).timestamp()
    for old in folder.iterdir():
        if old.is_file() and old.stat().st_mtime < cutoff:
            old.unlink(missing_ok=True)
    name = f"{secrets.token_hex(16)}{path.suffix.lower()}"
    _write(folder / name, path.read_bytes())
    return f"{config(db)['public_url'].rstrip('/')}/{PHOTO_DIR}/{name}"


CLICK = re.compile(r"/c/(\d{1,9})")


def clicks(db: Db) -> dict[int, int]:
    """Clicks on each card of the public page, counted from Caddy's log of POST /c/<number> (no IPs kept).

    Only the page owner's page exists, so anyone else gets nothing. Never raises.
    shortcut: re-reads every kept log file per call; keep running totals if the logs grow past a few MB.
    """
    folder = get_settings().click_log_dir
    if not folder or db.uid != page_owner(db.client):
        return {}
    counts: Counter[int] = Counter()
    for path in Path(folder).glob("clicks*.log*"):
        try:
            with (gzip.open if path.suffix == ".gz" else open)(path, "rt", encoding="utf-8", errors="replace") as f:
                for line in f:
                    try:
                        entry = json.loads(line)
                        match = entry["status"] == 204 and CLICK.fullmatch(entry["request"]["uri"])
                    except (ValueError, KeyError, TypeError):
                        continue
                    if match:
                        counts[int(match[1])] += 1
        except OSError:
            log.exception("could not read the click log %s", path)
    return dict(counts)


def refresh(db: Db) -> dict[str, int] | None:
    """Rewrite the public page from the person's list, if BIO_DIR is set and the page is theirs.

    Reads no documents once the list exists. Never raises: the page must not break drafts or jobs.
    """
    settings = get_settings()
    if not settings.bio_dir:
        return None
    try:
        if db.uid != page_owner(db.client):
            return None  # one public page for now (phase 1): the first allowed email's
        return publish(_edit(db, lambda d: None), Path(settings.bio_dir), Path(settings.static_dir))
    except Exception:
        log.exception("could not write the link-in-bio page to %s", settings.bio_dir)
        return None
