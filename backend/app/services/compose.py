"""Final text per platform: code-owned disclosure, price and link around the model's copy.

Disclosure follows the CONAR 2026 influencer guide: "#publi" is an accepted term (p. 22) and may sit in
any part of the post, caption included, as long as it's visible without tapping "mais" (pp. 8, 24).
Telegram/WhatsApp show the whole message, so it goes last; captions get cut after ~2 lines, so it goes
at the end of the first sentence.
"""

import re
from datetime import datetime
from decimal import Decimal
from html import escape, unescape

from app.store.records import Draft, Product
from app.services.copywriter import template_content
from app.services.drafts import format_brl

PUBLI = "#publi"
PREVIEW_CHARS = 110  # Instagram shows ~125 chars before "mais"; leave room for " #publi"
# Stands in for the tracked link in texts the owner copies; copying swaps in the real link (api/drafts copy_link).
LINK_PLACEHOLDER = "[cole o link]"
# Threads allows 500 characters and counts emoji by their UTF-8 bytes; counting every character by its
# bytes stays safely under (accented letters cost 2).
THREADS_MAX = 500
# How the reader reaches the product on each platform (docs/09-platform-voice.md). Code-owned, so the
# model never promises a link that isn't there. WhatsApp and Facebook posts carry the link itself.
CTA = {"instagram": "🛍️ Link na bio", "video": "🛍️ Link no perfil"}
# Reminders of each platform's own disclosure label, shown in the dashboard next to the copy.
PLATFORM_LABELS = {
    "instagram": 'Ative "Parceria paga" ao publicar.',
    "facebook": 'Ative "Parceria paga" ao publicar.',
    "video": 'TikTok: ative "Divulgação de conteúdo". YouTube: marque "Inclui promoção paga".',
}
_FIRST_SENTENCE = re.compile(r"^(.{1,%d}?[.!?…])(?=\s|$)" % PREVIEW_CHARS, re.S)


def with_publi(text: str) -> str:
    """Put #publi at the end of the first sentence so it shows in the caption preview."""
    m = _FIRST_SENTENCE.match(text)
    if m:
        return f"{m.group(1)} {PUBLI}{text[m.end():]}"
    first, sep, rest = text.partition("\n")
    if len(first) <= PREVIEW_CHARS:
        return f"{first} {PUBLI}{sep}{rest}"
    return f"{PUBLI} {text}"


def content_of(draft: Draft, product: Product) -> dict:
    return draft.content or template_content(product)


def price_and_date(draft: Draft, product: Product) -> tuple[Decimal, datetime]:
    if draft.price_override:
        return draft.price_override, draft.price_set_at or draft.created_at
    return product.price or Decimal(0), product.seen_at or draft.created_at


def _price_line(draft: Draft, product: Product) -> str:
    # No "(preço visto em …)": real deal channels don't use it, and approved drafts with a price older
    # than 48 h expire before publishing (services/drafts.PRICE_MAX_AGE).
    # Shopee's own rate, never a "De R$ …" worked out from it: a "de" price must be one the store really
    # charged (CDC art. 37), and the rounded rate can't give it back. A typed price drops it: the rate is Shopee's.
    off = f" ({product.discount_rate}% OFF)" if product.discount_rate and not draft.price_override else ""
    return f"✅ {format_brl(price_and_date(draft, product)[0])}{off}"


def _headline_hook(draft: Draft, content: dict) -> tuple[str, str]:
    if draft.content is None and draft.headline is None:
        # Drafts made before AI copy keep the full product title in .text: use the template instead.
        return content["message"]["headline"], content["message"]["hook"]
    return (draft.headline or content["message"]["headline"], draft.text or content["message"]["hook"])


def _tags(tags: list[str]) -> str:
    return " ".join(tags)


def _kicker(content: dict) -> list[str]:
    """The deal-channel opener ("ACHADO PRA COZINHA!"); copy written before v3 has none."""
    kicker = (content.get("message") or {}).get("kicker")
    return [kicker.upper()] if kicker else []


def telegram_html(draft: Draft, product: Product, link: str) -> str:
    content = content_of(draft, product)
    headline, hook = _headline_hook(draft, content)
    return "\n".join([
        *(escape(k, quote=True) for k in _kicker(content)),
        f"➡️ <b>{escape(headline, quote=True)}</b>",
        escape(hook, quote=True),
        "",
        _price_line(draft, product),
        f"🛒 {escape(link, quote=True)}",
        "",
        PUBLI,
    ])


def telegram_text(draft: Draft, product: Product, link: str) -> str:
    """The Telegram message as plain text, for posting it by hand."""
    return unescape(re.sub(r"</?b>", "", telegram_html(draft, product, link)))


def _fit(text: str, max_bytes: int) -> str:
    """Cut the end off to fit. #publi sits in the first sentence, so it stays."""
    if len(text.encode()) <= max_bytes:
        return text
    return text.encode()[:max_bytes - len("…".encode())].decode(errors="ignore").rstrip() + "…"


def for_channel(channel: str, draft: Draft, product: Product, link: str) -> tuple[str, dict]:
    """What an automatic channel posts: the main text, plus extra fields that channel needs."""
    if channel == "pinterest":
        t = platform_texts(draft, product)
        return t["pinterest_description"], {"title": t["pinterest_title"], "link": link}
    if channel == "instagram":
        return platform_texts(draft, product)["instagram"], {}
    if channel == "facebook":  # Facebook posts may carry the link itself
        c = content_of(draft, product)
        caption, tags = with_publi(c["social"]["caption"]), _tags(c["social"]["hashtags"])
        return f"{caption}\n\n🛒 {link}\n\n{tags}", {"link": link}
    if channel == "threads":  # 500 characters, no hashtags (Threads takes one topic tag)
        caption, tail = with_publi(content_of(draft, product)["social"]["caption"]), f"\n\n🛒 {link}"
        return _fit(caption, THREADS_MAX - len(tail.encode())) + tail, {"link": link}
    if channel in ("tiktok", "youtube"):
        t = platform_texts(draft, product)
        return t["video_caption"], {"title": t["shorts_title"]}
    return telegram_html(draft, product, link), {}


def _plain_whatsapp(text: str) -> str:
    return re.sub(r"[*_~`]", "", text)


def platform_texts(draft: Draft, product: Product) -> dict[str, str]:
    c = content_of(draft, product)
    headline, hook = _headline_hook(draft, c)
    caption, tags = with_publi(c["social"]["caption"]), _tags(c["social"]["hashtags"])
    link_line = f"🛒 {draft.link_override or LINK_PLACEHOLDER}"
    return {
        "whatsapp": "\n".join([*map(_plain_whatsapp, _kicker(c)), f"*{_plain_whatsapp(headline)}*",
                               _plain_whatsapp(hook), "", _price_line(draft, product), link_line, "", PUBLI]),
        "pinterest_title": c["pinterest"]["title"],
        "pinterest_description": f"{with_publi(c['pinterest']['description'])}\n\n{_tags(c['pinterest']['hashtags'])}",
        "instagram": f"{caption}\n\n{CTA['instagram']}\n\n{tags}",
        "facebook": f"{caption}\n\n{link_line}\n\n{tags}",
        # No #publi on screen: the guide accepts it in the description right below the video (p. 25).
        "video_hook": c["video"]["on_screen_hook"],
        "video_caption": f"{with_publi(c['video']['caption'])}\n\n{CTA['video']}\n\n{_tags(c['video']['hashtags'])}",
        "shorts_title": c["video"]["shorts_title"],
    }
