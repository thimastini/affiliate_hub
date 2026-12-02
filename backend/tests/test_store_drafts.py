"""Drafts and AI call logs in Firestore."""

from datetime import UTC, datetime, timedelta

from app.store import drafts
from app.store.records import Draft, LlmCall

NOW = datetime(2026, 12, 2, 15, tzinfo=UTC)


def _d(pid="shopee_1", **kw):
    return Draft(id="", product_id=pid, channel="telegram", text="t", **kw)


def test_save_assigns_an_id_and_get_reads_it_back(db):
    d = drafts.save(db, _d())
    assert d.id and drafts.get(db, d.id).product_id == "shopee_1"
    assert drafts.get(db, "nope") is None


def test_lists_counts_and_due(db):
    drafts.save(db, _d(status="approved", scheduled_for=NOW - timedelta(minutes=1)))
    drafts.save(db, _d(status="approved", scheduled_for=NOW + timedelta(hours=1)))
    drafts.save(db, _d(status="pending"))
    assert drafts.counts(db) == {"approved": 2, "pending": 1}
    assert [d.status for d in drafts.list_drafts(db, "pending")] == ["pending"]
    assert len(drafts.list_drafts(db, None)) == 3
    assert [d.scheduled_for for d in drafts.due(db, NOW)] == [NOW - timedelta(minutes=1)]


def test_recent_product_ids_and_created_since(db):
    drafts.save(db, _d("shopee_a", status="pending", created_at=NOW - timedelta(days=1)))
    drafts.save(db, _d("shopee_b", status="rejected", created_at=NOW - timedelta(days=1)))
    drafts.save(db, _d("shopee_c", status="published", created_at=NOW - timedelta(days=30)))
    assert drafts.recent_product_ids(db, NOW - timedelta(days=14)) == {"shopee_a"}
    assert drafts.created_since(db, NOW - timedelta(days=2)) == 2


def test_llm_calls_are_logged_and_add_to_the_drafts_cost(db):
    d = drafts.save(db, _d())
    drafts.log_llm_call(db, LlmCall(id="", draft_id=d.id, model="m", pool="paid", ok=True, cost=0.002, created_at=NOW, billed=True))
    drafts.log_llm_call(db, LlmCall(id="", draft_id=d.id, model="m", pool="free", ok=False, created_at=NOW))
    drafts.log_llm_call(db, LlmCall(id="", draft_id=d.id, model="m", pool="paid", ok=False, created_at=NOW))
    assert drafts.get(db, d.id).ai_cost == 0.002
    assert drafts.paid_calls_since(db, NOW - timedelta(hours=1)) == 1
    assert sorted(c.pool for c in drafts.llm_calls(db, limit=5)) == ["free", "paid", "paid"]
