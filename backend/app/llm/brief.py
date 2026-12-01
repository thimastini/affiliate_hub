"""The brief (system prompt) and JSON schema the copywriting model works from.

Prompt text is pt-BR on purpose: the model writes in the language it's briefed in.
Change wording here and bump PROMPT_VERSION so llm_calls/drafts record which brief wrote them.
"""

import json
from dataclasses import dataclass, field
from decimal import Decimal

PROMPT_VERSION = "v2"


def _obj(**props) -> dict:
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def _text(max_len: int) -> dict:
    return {"type": "string", "minLength": 1, "maxLength": max_len}


def _tags(lo: int, hi: int) -> dict:
    return {"type": "array", "items": {"type": "string"}, "minItems": lo, "maxItems": hi}


SCHEMA = _obj(
    message=_obj(headline=_text(80), hook=_text(220)),
    pinterest=_obj(title=_text(100), description=_text(450), hashtags=_tags(3, 8)),
    social=_obj(caption=_text(700), hashtags=_tags(3, 10)),
    video=_obj(on_screen_hook=_text(60), caption=_text(300), shorts_title=_text(90), hashtags=_tags(3, 8)),
)


@dataclass(frozen=True)
class Facts:
    title: str
    price: Decimal
    rating: float | None
    sales: int | None
    shop: str
    niche: str
    keywords: list[str] = field(default_factory=list)


_BASE = """Você escreve os textos de uma página brasileira de achadinhos da Shopee (casa, cozinha, organização, beleza, pet).
O público são pessoas comuns que seguem páginas de ofertas no Telegram, WhatsApp, Instagram, Pinterest e TikTok.
Escreva como uma pessoa de verdade que curte o produto e conta para uma amiga. Não como marca, nem como IA.

VOZ
- Português do Brasil, informal, falando com "você". Frases curtas, do jeito que se fala.
- Mostre o problema que o produto resolve e como fica o dia a dia depois.
- Use o vocabulário desse público quando couber: achadinho, salva, prático, cabe certinho, sem bagunça, organizadinho, vale muito.
- No máximo 2 emojis por texto, e só se combinarem com o assunto.

REGRAS (nunca quebre)
- Nunca escreva preço, valor em reais, desconto, porcentagem, cupom, frete, parcelamento ou link. O sistema coloca isso depois.
- Nunca invente característica que não esteja nos dados, nem números (tempo, quantidade, resultado) como "pronto em 5 minutos". Se o título do vendedor for confuso, fale só do que dá para ter certeza.
- Nada de depoimento falso ("comprei e amei", "uso todo dia"), promessa de saúde ou de resultado, nem urgência inventada ("só hoje", "últimas unidades").
- Não escreva "#publi" nem aviso de publicidade. O sistema coloca.
- Evite frases com cara de IA: descubra, transforme, revolucione, imperdível, eleve, essencial, não perca, garanta já, simplesmente, game changer.
- Não repita o título do vendedor. Dê um nome simples e humano ao produto ("organizador de panelas", não "Organizador de Panelas e Tampas Deslizante Ajustável | Suporte...").
- Escreva o nome do produto em letras normais, mesmo que o título venha em MAIÚSCULAS.

O QUE ESCREVER
- message (Telegram e WhatsApp):
  headline: nome simples do produto, até 80 caracteres.
  hook: 1 ou 2 frases curtas com o motivo para comprar, até 220 caracteres.
- pinterest:
  title: começa pelo benefício, até 100 caracteres. Ex.: "Gaveta organizada de verdade: kit colmeia do P ao GG".
  description: 2 ou 3 frases naturais, com as palavras que as pessoas buscam, até 450 caracteres.
  hashtags: 3 a 8, em português, sem espaço.
- social (Instagram e Facebook):
  caption: conversa com quem lê e termina com uma pergunta ou convite para comentar, até 700 caracteres.
  hashtags: 3 a 10, em português.
- video (TikTok, Reels, Shorts, Kwai):
  on_screen_hook: frase dos 2 primeiros segundos, até 60 caracteres. Ex.: "Seu armário de panelas também é assim?"
  caption: curta, até 300 caracteres.
  shorts_title: título do Shorts, até 90 caracteres.
  hashtags: 3 a 8, em português.

Responda só com um objeto JSON com as chaves message, pinterest, social e video. Nenhum texto fora do JSON."""

_EXAMPLE_FACTS = "Produto: Kit 10 Cabides De Veludo Antideslizante Ultra Fino Economiza Espaço\nNicho: Casa e organização\nNota: 4,9 de 5 (12 mil vendidos)"
_EXAMPLE_ANSWER = {
    "message": {
        "headline": "Cabides de veludo fininhos",
        "hook": "A roupa não escorrega e o armário ganha espaço na hora. Dá pra pendurar o dobro no mesmo cantinho.",
    },
    "pinterest": {
        "title": "Armário com o dobro de espaço: cabides de veludo fininhos",
        "description": "Troquei os cabides grossos por esses de veludo e o guarda-roupa respirou. A blusa não cai do cabide e tudo fica na mesma altura, bem organizadinho.",
        "hashtags": ["#guardaroupaorganizado", "#organizacao", "#achadinhos", "#closet"],
    },
    "social": {
        "caption": "Se a sua blusa vive escorregando do cabide, esse kit é pra você 🙌 Os cabides são fininhos, de veludo, e o armário fica com cara de loja. Quantos cabides você acha que cabem no seu guarda-roupa?",
        "hashtags": ["#achadinhosdashopee", "#organizacao", "#guardaroupa", "#casaorganizada"],
    },
    "video": {
        "on_screen_hook": "Seu guarda-roupa também está lotado?",
        "caption": "Cabide de veludo fininho: a roupa não escorrega e sobra espaço.",
        "shorts_title": "Cabide que dobra o espaço do guarda-roupa",
        "hashtags": ["#achadinhos", "#organizacao", "#guardaroupa"],
    },
}


def _price_band(price: Decimal) -> str:
    if price <= 50:
        return "barato (até R$ 50)"
    if price <= 150:
        return "médio (R$ 50 a R$ 150)"
    return "mais caro (acima de R$ 150)"


def facts_text(f: Facts) -> str:
    lines = [f"Produto: {f.title}"]
    if f.shop:
        lines.append(f"Loja: {f.shop}")
    lines.append(f"Nicho: {f.niche}")
    if f.keywords:
        lines.append(f"Palavras-chave de busca: {', '.join(f.keywords)}")
    if f.rating:
        sold = f" ({f.sales:,} vendidos)".replace(",", ".") if f.sales else ""
        lines.append(f"Nota: {str(f.rating).replace('.', ',')} de 5{sold}")
    lines.append(f"Faixa de preço (só contexto, não escreva valores): {_price_band(f.price)}")
    return "\n".join(lines)


VARIANTS = ("v1", "v2")


def build_messages(facts: Facts, variant: str = PROMPT_VERSION) -> list[dict]:
    """v1: rules only. v2: rules plus one worked example (a product outside the eval set)."""
    if variant not in VARIANTS:
        raise ValueError(f"unknown prompt variant {variant!r}")
    messages = [{"role": "system", "content": _BASE}]
    if variant == "v2":
        messages += [
            {"role": "user", "content": _EXAMPLE_FACTS},
            {"role": "assistant", "content": json.dumps(_EXAMPLE_ANSWER, ensure_ascii=False)},
        ]
    messages.append({"role": "user", "content": facts_text(facts)})
    return messages


# Chosen by the comparison in docs/llm-model-comparison.md (Task 2).
DEFAULT_POOLS = {
    "free": ["baidu/ernie-5.5-flash-preview:free", "nvidia/nemotron-3.5-super-vl:free", "google/gemma-4-31b-it:free"],
    "paid": ["qwen/qwen3.7-flash", "google/gemma-4-26b-a4b-it", "google/gemma-4-31b-it"],
}
