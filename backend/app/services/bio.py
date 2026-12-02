"""The public link-in-bio page, written as static files for Caddy to serve read-only.

Security model (docs/10-bio-page-security.md): the page never talks to the hub. Every text and attribute
is escaped here, links and images must be https, and the page has no inline script or style, so the
strict CSP on the Caddy site holds. Only fixed file names are written, atomically.
"""

import logging
import os
import secrets
import shutil
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from html import escape
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.jobs.ingest import latest_offer
from app.models import Draft, Niche, Post, Product, Setting
from app.services import compose
from app.services.copywriter import _short_name
from app.services.drafts import format_brl
from app.timeutil import now_utc, to_sp

log = logging.getLogger(__name__)
ASSETS = Path(__file__).with_name("bio_assets")
# Each platform's own page, so each keeps its own tracked links: Instagram at "/", video apps at "/video/".
PAGES = {"instagram": "index.html", "video": "video/index.html"}
BIO_CHANNELS = tuple(PAGES)
# The channels whose posts each page lists: copies made by hand ("instagram", "video") and automatic posts.
PAGE_CHANNELS = {"instagram": ("instagram",), "video": ("video", "tiktok", "youtube")}
MAX_ITEMS = 300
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


def config(session: Session) -> dict:
    row = session.get(Setting, "bio")
    return {**DEFAULTS, **(row.value if row else {})}


def _https(url: str | None) -> str | None:
    """Only plain https URLs reach the page: no javascript:, data: or quotes to break out of an attribute."""
    if not url or not url.startswith("https://") or any(c in url for c in " \"'<>\\\n\r\t`"):
        return None
    return url


def items(session: Session, channel: str, now: datetime) -> list[Item]:
    rows = session.execute(
        select(Post, Draft, Product)
        .join(Draft, Draft.id == Post.draft_id)
        .join(Product, Product.id == Draft.product_id)
        .where(
            Post.channel.in_(PAGE_CHANNELS[channel]),
            Post.external_post_id.is_not(None),
            Post.external_post_id.not_like("dry-run-%"),  # simulated posts never went out
            Post.link.is_not(None),
            Post.published_at >= now - MAX_AGE,
            Product.excluded.is_(False),
        )
        .order_by(Post.id.desc())
        .limit(MAX_ITEMS)
    ).all()
    niches = {n.id: n.name for n in session.scalars(select(Niche))}
    out, seen = [], set()
    for post, draft, product in rows:
        link = _https(post.link)
        if link is None or draft.id in seen:  # one card per product post: the newest link
            continue
        seen.add(draft.id)
        price = compose.price_and_date(draft, product, latest_offer(session, product.id))[0]
        out.append(Item(
            number=post.id,
            name=(draft.headline or _short_name(product.title))[:90],
            price=price,
            link=link,
            image=_https(draft.image_url or product.image_url),
            niche=niches.get(product.niche_id, ""),
            added=post.published_at,
        ))
    return out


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


def publish(session: Session, out_dir: Path, static_dir: Path | None = None, now: datetime | None = None) -> dict[str, int]:
    now = now or now_utc()
    cfg = config(session)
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
        entries = items(session, channel, now)
        _write(out_dir / page, render(cfg, channel, entries, now))
        counts[channel] = len(entries)
    return counts


PHOTO_DIR = "m"  # public photo copies for platforms that download images by URL (TikTok photo posts)
PHOTO_TTL = timedelta(days=2)  # TikTok fetches them right away; old copies are removed


def public_photo(session: Session, path: Path) -> str | None:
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
    return f"{config(session)['public_url'].rstrip('/')}/{PHOTO_DIR}/{name}"


def refresh(session: Session) -> dict[str, int] | None:
    """Rewrite the page if BIO_DIR is set. Never raises: the page must not break drafts or jobs."""
    settings = get_settings()
    if not settings.bio_dir:
        return None
    try:
        return publish(session, Path(settings.bio_dir), Path(settings.static_dir))
    except Exception:
        log.exception("could not write the link-in-bio page to %s", settings.bio_dir)
        return None
