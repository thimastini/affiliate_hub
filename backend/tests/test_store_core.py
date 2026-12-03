"""The store core: one person at a time, exact money and aware times, post numbers, indexes."""

from datetime import UTC, datetime
from decimal import Decimal

from app.store import Db, base
from app.store.records import Product, dump, load


def test_money_and_time_survive_a_round_trip(db):
    p = Product(id="shopee_1", program="shopee", external_id="1", title="Fone", url="https://s/1",
                price=Decimal("29.90"), commission_rate=Decimal("0.07"),
                seen_at=datetime(2026, 12, 1, 15, tzinfo=UTC), updated_at=datetime(2026, 12, 1, 15, tzinfo=UTC))
    ref = db.col("products").document(p.id)
    ref.set(dump(p))
    loaded = load(Product, ref.get())
    assert loaded.price == Decimal("29.90") and isinstance(loaded.price, Decimal)
    assert loaded.commission_rate == Decimal("0.07") and loaded.id == "shopee_1"
    assert loaded.seen_at == datetime(2026, 12, 1, 15, tzinfo=UTC) and loaded.seen_at.tzinfo is not None


def test_nested_money_in_maps_and_lists_survives(db):
    ref = db.col("t").document("x")
    ref.set(base.encode({"a": [Decimal("1.10"), {"b": Decimal("2")}]}))
    assert base.decode(ref.get().to_dict()) == {"a": [Decimal("1.10"), {"b": Decimal("2")}]}


def test_post_numbers_count_up_per_person(fs):
    a, b = Db(fs, "a"), Db(fs, "b")
    assert [a.next_post_number(), a.next_post_number()] == [1, 2]
    assert b.next_post_number() == 1


def test_every_declared_query_gets_an_index(fs, tmp_path):
    import sqlite3

    import app.store  # noqa: F401  (each store module registers its queries on import)

    fs.ensure_schema(base.INDEXES)
    names = {r[0] for r in sqlite3.connect(tmp_path / "hub.db").execute("SELECT name FROM sqlite_master WHERE type='index'")}
    missing = [q for q in base.INDEXES if "ix_" + "_".join([q[0], *(f for f, _ in q[1])]) not in names]
    assert base.INDEXES and not missing


def test_the_database_file_never_reuses_the_old_hub_db(tmp_path, monkeypatch):
    """data/hub.db is the pre-Firestore SQLAlchemy file, with its own niches and conversions tables: leave it be."""
    from app.auth import get_db
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "data_dir", str(tmp_path / "d"))
    monkeypatch.setattr(get_settings(), "database_path", None)
    assert get_db.__wrapped__().path == str(tmp_path / "d" / "store.db")
