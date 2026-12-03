"""The brief (system prompt) and JSON schema the copywriting model works from.

Prompt text is pt-BR on purpose: the model writes in the language it's briefed in.
Change wording here and bump PROMPT_VERSION so llm_calls/drafts record which brief wrote them.
"""

import json
from dataclasses import dataclass, field
from decimal import Decimal

PROMPT_VERSION = "v3"
SECTIONS = ("message", "pinterest", "social", "video")


def _obj(**props) -> dict:
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def _text(max_len: int) -> dict:
    return {"type": "string", "minLength": 1, "maxLength": max_len}


def _tags(lo: int, hi: int) -> dict:
    return {"type": "array", "items": {"type": "string"}, "minItems": lo, "maxItems": hi}


SECTION_SCHEMAS = {
    "message": _obj(kicker=_text(40), headline=_text(80), hook=_text(200)),
    "pinterest": _obj(title=_text(100), description=_text(400), hashtags=_tags(2, 5)),
    "social": _obj(caption=_text(500), hashtags=_tags(3, 8)),
    "video": _obj(on_screen_hook=_text(50), caption=_text(220), shorts_title=_text(80), hashtags=_tags(3, 5)),
}
SCHEMA = _obj(**SECTION_SCHEMAS)


def schema_for(section: str | None) -> dict:
    """The whole answer, or one platform wrapped in its key: {"social": {...}}."""
    return SCHEMA if section is None else _obj(**{section: SECTION_SCHEMAS[section]})


@dataclass(frozen=True)
class Facts:
    title: str
    price: Decimal
    rating: float | None
    sales: int | None
    shop: str
    category: str
    keywords: list[str] = field(default_factory=list)
    discount_rate: int = 0  # the "-68%" Shopee shows
    trust: str = ""  # "Loja Oficial" or "Indicado"


_CORE = """Você escreve textos para uma página brasileira de achadinhos da Shopee (casa, cozinha, organização, beleza, pet).
Quem escreve é a pessoa que garimpa achadinhos e mostra o que encontrou. Fale como gente, não como marca nem como IA.

VOZ (todas as redes)
- Português do Brasil, informal, frases curtas, do jeito que se fala.
- Você é quem garimpou: pode dizer "achei", "separei", "encontrei", "olha o que eu achei". Nunca diga que usa, testou, comprou ou tem o produto.
- Mostre o problema que o produto resolve e como fica o dia a dia depois.
- Pode falar com "você" ou com o grupo ("gente", "quem aí"). Não presuma o gênero de quem lê: "Cansou de...?", não "Cansada de...?".
- Vocabulário desse público, com moderação: achadinho, achado, salva, prático, cabe certinho, organizadinho, sem bagunça, vale muito.
- Se a faixa de preço for "barato", pode dizer "precinho", "baratinho" ou "sem gastar muito". Nunca escreva o valor.
- Pode elogiar o achado ("que achado", "achado incrível"), nunca invente qualidade técnica.

REGRAS (nunca quebre)
- Nunca escreva preço, valor em reais, desconto, porcentagem, cupom, frete, parcelamento ou link. O sistema coloca isso depois.
- Nunca invente característica que não esteja nos dados, nem números (tempo, quantidade, resultado). Se o título do vendedor for confuso, fale só do que dá para ter certeza.
- Nada de depoimento ("comprei", "uso todo dia", "tenho aqui em casa", "testei", "aprovei"), promessa de saúde ou de resultado, nem urgência ("só hoje", "corre", "últimas unidades", "acaba rápido").
- Não escreva "#publi", aviso de publicidade, "link na bio" nem chamada para o link. O sistema coloca.
- Evite frases com cara de IA: descubra, transforme, revolucione, imperdível, eleve, essencial, não perca, garanta já, simplesmente, game changer.
- Dê um nome simples e humano ao produto ("organizador de panelas", não o título inteiro do vendedor), em letras normais mesmo que o título venha em MAIÚSCULAS."""

_GUIDES = {
    "message": """TELEGRAM E WHATSAPP (chave "message")
Quem lê está rolando dezenas de ofertas no grupo. O texto é um alerta rápido de achado: bate o olho e entende.
- kicker: chamada de 2 a 5 palavras reagindo ao achado, até 40 caracteres. Ex.: "Achado pra cozinha!", "Gaveta organizada no precinho". Sem urgência e sem preço.
- headline: nome simples do produto, até 80 caracteres.
- hook: 1 ou 2 frases curtas com o problema que resolve, até 200 caracteres. Sem pergunta, sem hashtag, no máximo 1 emoji.""",
    "pinterest": """PINTEREST (chave "pinterest")
Quem chega está buscando uma ideia ("organização de cozinha", "cabide que economiza espaço"). Escreva como uma boa resposta para essa busca: calmo, descritivo, inspirador. Pouca gíria.
- title: começa pelas palavras que a pessoa digitaria na busca e depois vem o benefício, até 100 caracteres. Ex.: "Organizador de gaveta de cozinha: tudo no lugar e fácil de achar".
- description: 2 ou 3 frases naturais, até 400 caracteres. A primeira frase tem até 90 caracteres e repete a palavra principal da busca. Fale do cômodo e da situação de uso. No máximo 1 emoji.
- hashtags: 2 a 5, em português, sem espaço.""",
    "social": """INSTAGRAM E FACEBOOK (chave "social")
Quem lê segue uma amiga que garimpa achadinhos. Tom caloroso, animado e próximo.
- caption: até 500 caracteres.
  A primeira frase tem até 90 caracteres e funciona sozinha, porque é o que aparece antes do "mais": uma pergunta sobre o problema, ou "Achei..."/"Separei..." com o benefício.
  Depois, 1 ou 2 frases sobre o que muda no dia a dia, na voz de quem garimpou.
  Termine com uma pergunta para a pessoa comentar.
  1 a 3 emojis, como pontuação no fim das frases.
- hashtags: 3 a 8, em português, misturando produto, cômodo e #achadinhos.""",
    "video": """VÍDEO CURTO: TIKTOK, REELS, YOUTUBE SHORTS, KWAI (chave "video")
O vídeo mostra o produto em uso. O texto prende nos 2 primeiros segundos e ajuda a busca da rede.
- on_screen_hook: frase na tela no começo do vídeo, até 50 caracteres. Curiosidade ou problema: "Sua gaveta também é assim?", "Olha o que eu achei pra cozinha".
- caption: até 220 caracteres. Começa com as palavras de busca (o que é o produto e onde se usa) e segue com uma frase curta de benefício. A primeira frase tem até 90 caracteres.
- shorts_title: título do YouTube Shorts, até 80 caracteres: palavra de busca e benefício. Pode destacar 1 palavra em MAIÚSCULAS (ex.: SHOPEE, COZINHA).
- hashtags: 3 a 5, em português, incluindo #shopee ou #achadinhos.""",
}

_EXAMPLE_FACTS = (
    "Produto: Kit 10 Cabides De Veludo Antideslizante Ultra Fino Economiza Espaço\n"
    "Nicho: Casa e organização\n"
    "Nota: 4,9 de 5 (12.000 vendidos)\n"
    "Faixa de preço (só contexto, não escreva valores): barato (até R$ 50)"
)
_EXAMPLE_ANSWER = {
    "message": {
        "kicker": "Armário com mais espaço!",
        "headline": "Cabides de veludo fininhos",
        "hook": "A blusa não escorrega e o cabide fininho libera espaço no guarda-roupa. Fica tudo na mesma altura 👌",
    },
    "pinterest": {
        "title": "Cabide de veludo fino: guarda-roupa com mais espaço",
        "description": "Cabide de veludo fino para ganhar espaço no guarda-roupa. A roupa não escorrega e fica tudo alinhado, com cara de closet de loja. Boa ideia para armário pequeno.",
        "hashtags": ["#guardaroupaorganizado", "#organizacao", "#closet"],
    },
    "social": {
        "caption": "Sua blusa também vive caindo do cabide? 🙈 Achei esses cabides de veludo fininhos: a roupa fica no lugar e o armário ganha espaço. Separei pra quem tem guarda-roupa pequeno e quer tudo organizadinho sem gastar muito. Quantos cabides cabem no seu? 👇",
        "hashtags": ["#achadinhosdashopee", "#organizacao", "#guardaroupa", "#casaorganizada"],
    },
    "video": {
        "on_screen_hook": "Seu guarda-roupa também é assim?",
        "caption": "Cabide de veludo fino para guarda-roupa pequeno. A roupa não escorrega e sobra espaço.",
        "shorts_title": "Cabide de veludo que libera ESPAÇO no guarda-roupa",
        "hashtags": ["#achadinhos", "#shopee", "#organizacao"],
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
    if f.trust:
        lines.append(f"Selo da loja: {f.trust}")
    lines.append(f"Categoria: {f.category}")
    if f.keywords:
        lines.append(f"Palavras-chave de busca: {', '.join(f.keywords)}")
    if f.rating:
        sold = f" ({f.sales:,} vendidos)".replace(",", ".") if f.sales else ""
        lines.append(f"Nota: {str(f.rating).replace('.', ',')} de 5{sold}")
    if f.discount_rate:
        lines.append(f"Desconto: {f.discount_rate}%")
    lines.append(f"Faixa de preço (só contexto, não escreva valores): {_price_band(f.price)}")
    return "\n".join(lines)


VARIANTS = ("v3",)


def build_messages(facts: Facts, variant: str = PROMPT_VERSION, section: str | None = None) -> list[dict]:
    """The brief for every platform in one answer, or (section=...) for one platform only."""
    if variant not in VARIANTS:
        raise ValueError(f"unknown prompt variant {variant!r}")
    sections = SECTIONS if section is None else (section,)
    if section is None:
        shape = "Responda só com um objeto JSON com as chaves message, pinterest, social e video."
    else:
        shape = f'Responda só com um objeto JSON no formato {{"{section}": {{...}}}}.'
    system = "\n\n".join([_CORE, *(_GUIDES[s] for s in sections), shape + " Nenhum texto fora do JSON."])
    example = {s: _EXAMPLE_ANSWER[s] for s in sections}
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": _EXAMPLE_FACTS},
        {"role": "assistant", "content": json.dumps(example, ensure_ascii=False)},
        {"role": "user", "content": facts_text(facts)},
    ]


# Chosen by the comparison in docs/llm-model-comparison.md (Task 2).
DEFAULT_POOLS = {
    "free": ["baidu/ernie-5.5-flash-preview:free", "nvidia/nemotron-3.5-super-vl:free", "google/gemma-4-31b-it:free"],
    "paid": ["qwen/qwen3.7-flash", "google/gemma-4-26b-a4b-it", "google/gemma-4-31b-it"],
}
