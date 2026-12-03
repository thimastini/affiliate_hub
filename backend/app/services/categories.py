"""Keeps the shared list of Shopee's categories current (weekly), with Portuguese names."""

import logging
from collections.abc import Callable
from datetime import datetime

from google.cloud import firestore

from app.store import categories
from app.store.records import ShopeeCategory

TRANSLATE_BATCH = 40  # names per AI call: a few hundred at once would overflow the reply and lose them all
MISSES_TO_GONE = 3  # weekly refreshes in a row without a category before it shows as gone
log = logging.getLogger(__name__)
Translate = Callable[[list[str]], dict[str, str]]  # English names -> Portuguese


def refresh(client: firestore.Client, connector, translate: Translate | None, now: datetime) -> str:
    """Read Shopee's categories, add new ones, and count the missing. Nothing is written if Shopee fails."""
    top = connector.fetch_top_categories()
    feed = connector.fetch_feed_categories()
    found: dict[str, tuple[int, str | None, str]] = {cid: (1, None, name) for cid, name in top}
    for l1, l1_name, l2, l2_name in feed:
        found.setdefault(l1, (1, None, l1_name))
        found[l2] = (2, l1, l2_name)
    known = categories.shared(client)
    changed: dict[str, ShopeeCategory] = {}
    for cid, (level, parent, name_en) in found.items():
        c = known.get(cid) or ShopeeCategory(id=cid, level=level)
        before = (c.level, c.parent, c.name_en, c.misses, c.gone_since)
        c.level, c.parent, c.name_en, c.misses, c.gone_since = level, parent, name_en, 0, None
        if cid not in known or before != (c.level, c.parent, c.name_en, c.misses, c.gone_since):
            changed[cid] = c
    gone = 0
    for cid, c in known.items():
        if cid in found or (c.level == 2 and not feed):
            continue  # no feeds listed this week says nothing about subcategories
        c.misses += 1
        if c.misses >= MISSES_TO_GONE and c.gone_since is None:
            c.gone_since, gone = now, gone + 1
        changed[cid] = c
    unnamed = [c for c in [*changed.values(), *known.values()] if not c.name_pt and c.name_en]
    if unnamed:
        names = _translated(translate, sorted({c.name_en for c in unnamed})) if translate else {}
        for c in unnamed:
            # Without the AI, the English name; with it, a name it missed stays empty (hidden) and is retried next week.
            c.name_pt = names.get(c.name_en, "") if translate else c.name_en
            if c.name_pt:
                changed[c.id] = c
    for c in changed.values():
        c.updated_at = now
    categories.save_shared(client, list(changed.values()))
    new = sum(1 for cid in found if cid not in known)
    return f"{len(found)} categories from Shopee: {new} new, {gone} gone"


def _translated(translate: Translate, names: list[str]) -> dict[str, str]:
    found: dict[str, str] = {}
    for start in range(0, len(names), TRANSLATE_BATCH):
        try:
            found |= translate(names[start:start + TRANSLATE_BATCH])
        except Exception:
            log.warning("could not translate %d category names; retrying next week", TRANSLATE_BATCH, exc_info=True)
    return found


def seen_subcategories(client: firestore.Client, pairs: set[tuple[str, str]], now: datetime) -> None:
    """Subcategories the searches met: new ones join the list (named at the next refresh); known ones aren't missed."""
    known = categories.shared(client)
    changed = []
    for l1, l2 in pairs:
        c = known.get(l2)
        if c is None:
            changed.append(ShopeeCategory(id=l2, level=2, parent=l1, updated_at=now))
        elif c.misses or c.gone_since:
            c.misses, c.gone_since, c.updated_at = 0, None, now
            changed.append(c)
    if changed:
        categories.save_shared(client, changed)


def translator(api_key: str) -> Translate:
    """Portuguese names from the AI, in one call per refresh (only names not seen before)."""
    from app.llm.brief import DEFAULT_POOLS
    from app.llm.openrouter import OpenRouterClient

    client = OpenRouterClient(api_key)

    def translate(names: list[str]) -> dict[str, str]:
        prompt = ("Traduza estes nomes de categorias de produtos da Shopee para o português do Brasil, como a Shopee "
                  "Brasil os mostra. Responda só com um objeto JSON: cada nome em inglês -> o nome em português.\n"
                  + "\n".join(names))
        data = client.complete(DEFAULT_POOLS["paid"][0], [{"role": "user", "content": prompt}], strict_schema=False).data
        return {k: v.strip() for k, v in data.items() if isinstance(v, str) and v.strip()}

    return translate
