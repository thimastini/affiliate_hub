"""Code-side gate for model output. Anything that fails here counts as a model failure."""

import json
import re
import unicodedata

from app.llm.brief import SECTION_SCHEMAS

BANNED = (
    "descubra", "transforme", "transformar", "revolucion", "imperdivel", "eleve ", "game changer",
    "nao perca", "garanta ja", "so hoje", "ultimas unidades", "acaba rapido",
    # Usage claims: the page curates, it doesn't own or test the products (CDC art. 37, CONAR Anexo Q).
    "comprei", "uso todo dia", "tenho aqui em casa", "testei", "aprovei",
)
# Text whose first sentence must fit the feed preview, so the #publi code adds after it stays visible.
LEAD_SENTENCE = {"social.caption": 110, "video.caption": 110, "pinterest.description": 110}
_SENTENCE_END = re.compile(r"[.!?…](?=\s|$)")
FORBIDDEN = (
    (re.compile(r"R\$"), "price (R$)"),
    (re.compile(r"\d\s?%"), "percentage"),
    (re.compile(r"https?://|www\.", re.I), "link"),
    (re.compile(r"frete\s+gr[aá]tis", re.I), "frete grátis"),
    (re.compile(r"\bcupo[mn]", re.I), "coupon"),
    (re.compile(r"#\s?publi", re.I), "#publi (added by code)"),
    (re.compile(r"\d[\d.,]*\s*(reais|real)\b", re.I), "price (reais)"),
    (re.compile(r"\b[a-z0-9-]+\.(com|br|ly|me|io|net|link|co)(\.br)?(/\S*)?\b", re.I), "link (domain)"),
)


def _fold(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


def extract_json(text: str) -> dict:
    """The first JSON object in the text, tolerating ```json fences and prose around it."""
    try:
        value = json.loads(text)
        if isinstance(value, dict):
            return value
    except (json.JSONDecodeError, TypeError):
        pass
    decoder = json.JSONDecoder()
    for i, ch in enumerate(text or ""):
        if ch == "{":
            try:
                value, _ = decoder.raw_decode(text[i:])
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict):
                return value
    raise ValueError("no JSON object found")


def _strings(data: dict) -> list[tuple[str, str]]:
    out = []
    for section, fields in data.items():
        if not isinstance(fields, dict):
            continue  # wrong shape is reported by check(); here we only scan text
        for name, value in fields.items():
            values = value if isinstance(value, list) else [value]
            out += [(f"{section}.{name}", v) for v in values if isinstance(v, str)]
    return out


def lead_sentence(text: str) -> str:
    m = _SENTENCE_END.search(text)
    return text[: m.end()] if m else text.split("\n", 1)[0]


def check(data: dict, sections: tuple[str, ...] | None = None) -> list[str]:
    """Problems with a model answer (all platforms, or just `sections`); an empty list means it can be used."""
    errors = []
    if not isinstance(data, dict):
        return ["answer is not an object"]
    for section in sections or tuple(SECTION_SCHEMAS):
        spec = SECTION_SCHEMAS[section]
        block = data.get(section)
        if not isinstance(block, dict):
            errors.append(f"{section}: missing")
            continue
        for name, rule in spec["properties"].items():
            value = block.get(name)
            path = f"{section}.{name}"
            if rule["type"] == "string":
                if not isinstance(value, str) or not value.strip():
                    errors.append(f"{path}: missing")
                elif len(value) > rule["maxLength"]:
                    errors.append(f"{path}: {len(value)} chars > {rule['maxLength']}")
                elif path in LEAD_SENTENCE and len(lead_sentence(value)) > LEAD_SENTENCE[path]:
                    errors.append(f"{path}: first sentence {len(lead_sentence(value))} chars > {LEAD_SENTENCE[path]}")
            else:
                if not isinstance(value, list) or not all(isinstance(t, str) and t.strip() for t in value):
                    errors.append(f"{path}: not a list of strings")
                elif not rule["minItems"] <= len(value) <= rule["maxItems"]:
                    errors.append(f"{path}: {len(value)} hashtags, want {rule['minItems']}-{rule['maxItems']}")
    for path, text in _strings({k: v for k, v in data.items() if k in (sections or SECTION_SCHEMAS)}):
        for pattern, label in FORBIDDEN:
            if pattern.search(text):
                errors.append(f"{path}: contains {label}")
        folded = _fold(text)
        for phrase in BANNED:
            # Match at a word start: "isso hoje" must not trip "so hoje".
            if re.search(r"\b" + re.escape(phrase.strip()), folded):
                errors.append(f"{path}: banned phrase {phrase.strip()!r}")
    return errors


def normalize_hashtags(tags: list[str]) -> list[str]:
    return ["#" + re.sub(r"\s+", "", t).lstrip("#") for t in tags]
