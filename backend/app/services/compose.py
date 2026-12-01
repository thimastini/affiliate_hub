"""Final text per platform: code-owned disclosure, price and link around the model's copy."""

import re
from datetime import datetime
from decimal import Decimal
from html import escape

from app.models import Draft, Offer, Product
from app.services.copywriter import template_content
from app.services.drafts import format_brl
from app.timeutil import to_sp

STORES = {"shopee": "Shopee", "fixture": "Shopee", "mercado_livre": "Mercado Livre", "amazon": "Amazon"}
VIDEO_DISCLOSURE = "#publi"
WHATSAPP_LINK = "🛒 [cole o link]"
# Reminders of each platform's own disclosure label, shown in the dashboard next to the copy.
PLATFORM_LABELS = {
    "instagram": 'Ative "Parceria paga" ao publicar.',
    "facebook": 'Ative "Parceria paga" ao publicar.',
    "video": 'TikTok: ative "Divulgação de conteúdo". YouTube: marque "Inclui promoção paga".',
}


def store_name(program: str) -> str:
    return STORES.get(program, program.replace("_", " ").title())


def disclosure(store: str) -> str:
    return f"#publi | link de afiliado {store}"


def content_of(draft: Draft, product: Product) -> dict:
    return draft.content or template_content(product)


def price_and_date(draft: Draft, product: Product, offer: Offer | None) -> tuple[Decimal, datetime]:
    if draft.price_override:
        return draft.price_override, draft.price_set_at or draft.created_at
    return product.price or Decimal(0), offer.seen_at if offer else draft.created_at


def _price_line(draft: Draft, product: Product, offer: Offer | None) -> str:
    price, seen = price_and_date(draft, product, offer)
    return f"✅ {format_brl(price)} (preço visto em {to_sp(seen):%d/%m})"


def _headline_hook(draft: Draft, content: dict) -> tuple[str, str]:
    return (draft.headline or content["message"]["headline"], draft.text or content["message"]["hook"])


def _tags(tags: list[str]) -> str:
    return " ".join(tags)


def telegram_html(draft: Draft, product: Product, offer: Offer | None, link: str, store: str) -> str:
    headline, hook = _headline_hook(draft, content_of(draft, product))
    return "\n".join([
        escape(disclosure(store)),
        "",
        f"➡️ <b>{escape(headline, quote=True)}</b>",
        escape(hook, quote=True),
        "",
        _price_line(draft, product, offer),
        f"🛒 {escape(link, quote=True)}",
    ])


def _plain_whatsapp(text: str) -> str:
    return re.sub(r"[*_~`]", "", text)


def platform_texts(draft: Draft, product: Product, offer: Offer | None, store: str) -> dict[str, str]:
    c = content_of(draft, product)
    headline, hook = _headline_hook(draft, c)
    head = disclosure(store)
    caption = f"{head}\n\n{c['social']['caption']}\n\n{_tags(c['social']['hashtags'])}"
    return {
        "whatsapp": "\n".join([head, "", f"*{_plain_whatsapp(headline)}*", _plain_whatsapp(hook), "",
                               _price_line(draft, product, offer), WHATSAPP_LINK]),
        "pinterest_title": c["pinterest"]["title"],
        "pinterest_description": f"{head}\n\n{c['pinterest']['description']}\n\n{_tags(c['pinterest']['hashtags'])}",
        "instagram": caption,
        "facebook": caption,
        "video_hook": f"{VIDEO_DISCLOSURE}\n{c['video']['on_screen_hook']}",
        "video_caption": f"{head}\n\n{c['video']['caption']}\n\n{_tags(c['video']['hashtags'])}",
        "shorts_title": c["video"]["shorts_title"],
    }
