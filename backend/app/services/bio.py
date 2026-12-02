"""The public link-in-bio page, written as static files for Caddy to serve read-only.

Security model (docs/10-bio-page-security.md): the page never talks to the hub. Every text and attribute
is escaped here, links and images must be https, and the page has no inline script or style, so the
strict CSP on the Caddy site holds. Only fixed file names are written, atomically.

Each person's items and page settings live in one JSON file on the server (data_dir/bio/<uid>.json),
kept up to date when posts go out or drafts change, so rendering the page reads no documents.
"""

import json
import logging
import os
import secrets
import shutil
import threading
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from html import escape
from pathlib import Path

from google.cloud import firestore
from google.cloud.firestore_v1.base_query import FieldFilter

from app.config import get_settings
from app.services.copywriter import _short_name
from app.services.drafts import format_brl
from app.store import Db, catalog, posts
from app.store.records import Draft, Post, Product
from app.store.users import get_setting
from app.timeutil import as_utc, now_utc, to_sp

log = logging.getLogger(__name__)
ASSETS = Path(__file__).with_name("bio_assets")
# Each platform's own page, so each keeps its own tracked links: Instagram at "/", video apps at "/video/".
PAGES = {"instagram": "index.html", "video": "video/index.html"}
BIO_CHANNELS = tuple(PAGES)
# The channels whose posts each page lists: copies made by hand ("instagram", "video") and automatic posts.
PAGE_CHANNELS = {"instagram": ("instagram",), "video": ("video", "tiktok", "youtube")}
MAX_ITEMS = 100  # per page
MAX_AGE = timedelta(days=90)
NEW_FOR = timedelta(hours=48)
DEFAULTS = {
    "title": "Achadinhos",
    "subtitle": "Os achados que eu separei, cada um com o seu link.",
    "whatsapp_url": "",
    "telegram_url": "",
    "public_url": "https://achados.fiders.com.br",
    "contact_email": "",
    "owner": "",  # who runs the page (the LGPD controller) in the privacy policy; empty uses the page name
}
FONTS = {"display.woff2": "bricolage-grotesque-latin-wght-normal-", "body.woff2": "figtree-latin-wght-normal-"}


@dataclass(frozen=True)
class Item:
    number: int
    name: str
    price: Decimal
    link: str
    image: str | None
    niche: str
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
            "niche": post.niche, "added": as_utc(post.published_at).isoformat()}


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
    return {**DEFAULTS, **get_setting(db, "bio")}


def items(data: dict, channel: str, now: datetime) -> list[Item]:
    out, seen = [], set()
    for i in sorted(data["items"], key=lambda i: -i["number"]):
        added = datetime.fromisoformat(i["added"])
        link = _https(i["link"])
        if i["page"] != channel or link is None or now - added > MAX_AGE or i["draft_id"] in seen:
            continue  # one card per product post: the newest link
        seen.add(i["draft_id"])
        out.append(Item(number=i["number"], name=i["name"], price=Decimal(i["price"]), link=link,
                        image=_https(i["image"]), niche=i["niche"], added=added))
        if len(out) == MAX_ITEMS:
            break
    return out


def page_owner(client: firestore.Client) -> str | None:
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
        f'<li class="item" id="n{item.number}" data-n="{item.number}" data-q="{_e(item.name.lower())}" data-niche="{_e(item.niche)}">'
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


def render(cfg: dict, channel: str, entries: list[Item], now: datetime) -> str:
    title, subtitle = cfg["title"], cfg["subtitle"]
    initial = (title.strip()[:1] or "A").upper()
    groups = "".join(
        f'<a class="group" href="{_e(url)}" rel="noopener" target="_blank">{label}</a>'
        for label, url in (("Grupo no WhatsApp", _https(cfg["whatsapp_url"])), ("Canal no Telegram", _https(cfg["telegram_url"])))
        if url
    )
    niches = sorted({i.niche for i in entries if i.niche})
    chips = (
        '<div class="chips" role="group" aria-label="Filtrar por tipo" hidden>'
        '<button type="button" aria-pressed="true" data-niche="">Tudo</button>'
        + "".join(f'<button type="button" aria-pressed="false" data-niche="{_e(n)}">{_e(n)}</button>' for n in niches)
        + "</div>"
        if len(niches) > 1
        else ""
    )
    cards = "".join(_card(i, now) for i in entries)
    empty_all = (
        '<p class="empty">Os achados aparecem aqui assim que eu postar. Volte daqui a pouquinho!</p>' if not entries else ""
    )
    page_kind = "vídeos" if channel == "video" else "posts"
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
<meta name="theme-color" content="#0e1524" media="(prefers-color-scheme: dark)">
<meta name="theme-color" content="#eef1f5" media="(prefers-color-scheme: light)">
<meta name="referrer" content="strict-origin-when-cross-origin">
<meta property="og:title" content="{_e(title)}">
<meta property="og:description" content="{_e(subtitle)}">
<link rel="icon" href="{base}assets/icon.svg" type="image/svg+xml">
<link rel="preload" href="{base}assets/display.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{base}assets/bio.css">
<script src="{base}assets/bio.js" defer></script>
</head>
<body>
<main>
<header class="top">
<span class="mono" aria-hidden="true">{_e(initial)}</span>
<h1>{_e(title)}</h1>
<p class="sub">{_e(subtitle)}</p>
<p class="disc">Contém links de afiliado #publi</p>
{f'<nav class="groups" aria-label="Meus grupos">{groups}</nav>' if groups else ""}
</header>
<form class="find" role="search" action="#" autocomplete="off">
<label for="q">Procurar achado</label>
<div class="field"><svg aria-hidden="true" viewBox="0 0 24 24" width="20" height="20"><circle cx="11" cy="11" r="7" fill="none" stroke="currentColor" stroke-width="2.2"/><path d="m20 20-3.5-3.5" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg><input id="q" name="q" type="search" inputmode="search" placeholder="Busque pelo nome, ex.: gaveta" enterkeyhint="search"></div>
<p class="hint">Os achados dos meus {page_kind} mais novos ficam no topo.</p>
</form>
{chips}
<p class="none" hidden>Nenhum achado com essa busca. Os mais novos estão no topo.</p>
{empty_all}
<ol class="list">{cards}</ol>
<footer>
<p>Links de afiliado: posso ganhar uma comissão se você comprar, sem custo extra pra você. Preços podem mudar na loja.</p>
<p>Atualizado em {_e(updated)}. <a href="{base}privacidade/">Privacidade</a> · <a href="{base}termos/">Termos</a></p>
</footer>
</main>
</body>
</html>
"""


def render_privacy(cfg: dict, now: datetime) -> str:
    """Privacy policy for the page and for the Pinterest app (Pinterest requires a public link)."""
    title = _e(cfg["title"])
    owner = _e((cfg.get("owner") or "").strip() or cfg["title"])
    email = (cfg.get("contact_email") or "").strip()
    contact = (
        f'pelo e-mail <a href="mailto:{_e(email)}">{_e(email)}</a>'
        if email and "@" in email and all(c not in email for c in " <>\"'")
        else "pelas redes sociais onde você encontrou este link"
    )
    updated = to_sp(now).strftime("%d/%m/%Y")
    return f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Política de privacidade: {title}</title>
<meta name="color-scheme" content="dark light">
<link rel="icon" href="../assets/icon.svg" type="image/svg+xml">
<link rel="stylesheet" href="../assets/bio.css">
</head>
<body>
<main class="legal">
<p><a href="../">← Voltar aos achados</a></p>
<h1>Política de privacidade</h1>
<p class="sub">{title}. Atualizada em {updated}.</p>
<h2>Quem é o responsável</h2>
<p>Esta página de achadinhos é mantida por {owner}, responsável (controlador) pelos dados tratados aqui, nos termos da Lei Geral de Proteção de Dados (Lei 13.709/2018, LGPD).</p>
<h2>O que esta página faz</h2>
<p>Ela reúne produtos que eu indico, cada um com um link de afiliado. Quando você compra por um desses links, a loja pode me pagar uma comissão, sem custo extra para você.</p>
<h2>Dados que coletamos</h2>
<p>Nenhum dado pessoal é pedido ou guardado por esta página: não há cadastro, formulário, cookies nem ferramentas de análise ou rastreamento.</p>
<p>Ao abrir a página, o servidor e o serviço de proteção e entrega que ele usa (Cloudflare) registram dados técnicos da visita, como endereço IP, data e hora e tipo de navegador. Esses registros servem apenas para segurança e prevenção de abuso (base legal: legítimo interesse, art. 7º, IX da LGPD) e são guardados por tempo limitado.</p>
<h2>Lojas, links de afiliado e imagens</h2>
<p>As fotos dos produtos são carregadas dos servidores da loja (como a Shopee), que recebe dados técnicos da sua conexão para exibi-las. Ao clicar em um achado, você vai para o site ou aplicativo da loja, que usa cookies próprios para identificar a compra feita pelo link de afiliado. A partir daí vale a política de privacidade da loja, e esta política não se aplica a sites de terceiros.</p>
<h2>Compartilhamento</h2>
<p>Não vendemos nem compartilhamos dados de visitantes. Eles só passam pelos provedores que mantêm a página no ar (hospedagem e Cloudflare). Os achados também são publicados nas nossas próprias contas em redes sociais, o que não envolve dados de quem visita esta página.</p>
<h2>Seus direitos</h2>
<p>Pela LGPD (art. 18), você pode pedir confirmação de que tratamos dados seus, acesso, correção, anonimização ou exclusão, e informações sobre compartilhamento. Para isso, fale conosco {contact}.</p>
<h2>Mudanças nesta política</h2>
<p>Se esta política mudar, a nova versão será publicada aqui, com a data de atualização no topo.</p>
</main>
</body>
</html>
"""


def render_terms(cfg: dict, now: datetime) -> str:
    """Terms of use, linked from the page and required by TikTok's app form."""
    title = _e(cfg["title"])
    owner = _e((cfg.get("owner") or "").strip() or cfg["title"])
    updated = to_sp(now).strftime("%d/%m/%Y")
    return f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Termos de uso: {title}</title>
<meta name="color-scheme" content="dark light">
<link rel="icon" href="../assets/icon.svg" type="image/svg+xml">
<link rel="stylesheet" href="../assets/bio.css">
</head>
<body>
<main class="legal">
<p><a href="../">← Voltar aos achados</a></p>
<h1>Termos de uso</h1>
<p class="sub">{title}. Atualizados em {updated}.</p>
<h2>O que é esta página</h2>
<p>Uma lista de produtos indicados por {owner}, publicada também nas nossas próprias contas em redes sociais. Usar a página é gratuito e não exige cadastro.</p>
<h2>Links de afiliado</h2>
<p>Os links levam à loja (como a Shopee) e são links de afiliado: se você comprar, a loja pode nos pagar uma comissão, sem custo extra para você. A compra, a entrega, as trocas e o pagamento são feitos diretamente com a loja, sob os termos dela.</p>
<h2>Preços e disponibilidade</h2>
<p>Preços, cupons e estoque são definidos pela loja e podem mudar a qualquer momento. O que vale é o que aparece na loja na hora da compra.</p>
<h2>Responsabilidade</h2>
<p>Indicamos produtos de boa-fé, mas não somos vendedores nem fabricantes e não respondemos pelo produto, pela entrega ou pelo atendimento da loja.</p>
<h2>Conteúdo</h2>
<p>Textos, fotos e vídeos publicados por nós são nossos ou usados com permissão. Imagens de produtos pertencem às lojas e marcas.</p>
<h2>Privacidade</h2>
<p>Como tratamos dados está na <a href="../privacidade/">política de privacidade</a>.</p>
<h2>Mudanças</h2>
<p>Se estes termos mudarem, a nova versão será publicada aqui, com a data de atualização no topo. Vale a lei brasileira.</p>
</main>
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
    for name in ("bio.css", "bio.js", "icon.svg"):
        _write(out_dir / "assets" / name, (ASSETS / name).read_bytes())
    fonts = static_dir / "assets" if static_dir else None
    for target, prefix in FONTS.items():
        found = sorted(fonts.glob(f"{prefix}*.woff2")) if fonts and fonts.is_dir() else []
        if found and not (out_dir / "assets" / target).exists():
            shutil.copyfile(found[0], out_dir / "assets" / target)
    _write(out_dir / "privacidade" / "index.html", render_privacy(cfg, now))
    _write(out_dir / "termos" / "index.html", render_terms(cfg, now))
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
