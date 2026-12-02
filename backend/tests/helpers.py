"""Shared setup for tests on the Firestore store."""

from app.connectors.fixture import FixtureConnector
from app.jobs.drafting import build_drafts
from app.jobs.ingest import ingest_offers
from app.store import Db, drafts
from app.store.records import Draft, LlmCall
from app.store.users import put_setting, update_user


def seeded_draft(db: Db, **fields) -> Draft:
    """One pending draft for a sample product, with template copy and an empty AI call log."""
    update_user(db, {"drafts_per_day": 1})
    ingest_offers(db, FixtureConnector())
    build_drafts(db)
    clear_llm_calls(db)
    d = drafts.list_drafts(db, "pending")[0]
    if fields:
        d.__dict__.update(fields)
        drafts.save(db, d)
    return d


def llm_rows(db: Db) -> list[LlmCall]:
    """Every logged AI call, oldest first."""
    return list(reversed(drafts.llm_calls(db, limit=500)))


def clear_llm_calls(db: Db) -> None:
    for ref in db.col("llmCalls").list_documents():
        ref.delete()
    for d in drafts.list_drafts(db, None):
        if d.ai_cost:
            d.ai_cost = 0.0
            drafts.save(db, d)


def set_pools(db: Db, **cfg) -> None:
    base = {"free": ["f1:free", "f2:free"], "paid": ["p1", "p2"], "free_enabled": True, "paid_enabled": True,
            "paid_daily_cap": 100}
    put_setting(db, "llm", {**base, **cfg})
