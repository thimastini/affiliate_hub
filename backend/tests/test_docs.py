"""The SQLite document layer behaves like the slice of Firestore the store uses."""

import re
import sqlite3
import threading
from datetime import UTC, datetime, timedelta, timezone

import pytest
from app.store import docs
from app.store.docs import DELETE_FIELD, ArrayRemove, ArrayUnion, FieldFilter, Increment, NotFound, Query


@pytest.fixture
def client(tmp_path):
    return docs.Client(tmp_path / "t.db")


@pytest.fixture
def col(client):
    return client.collection("users").document("u1").collection("drafts")


def ids(query):
    return [s.id for s in query.stream()]


def test_set_get_update_delete_round_trip(col):
    body = {"price": {"$dec": "19.90"}, "nested": {"a": [1, "x", None]}, "flag": True, "none": None}
    ref = col.document("d1")
    ref.set(body)
    snap = ref.get()
    assert snap.exists and snap.id == "d1" and snap.to_dict() == body and snap.get("nested.a") == [1, "x", None]
    assert snap.reference.id == "d1"
    ref.update({"flag": False})
    assert ref.get().to_dict() == {**body, "flag": False}
    ref.delete()
    assert not ref.get().exists and ref.get().to_dict() is None


def test_merge_set_and_delete_field(client):
    ref = client.collection("users").document("u1")
    ref.set({"settings": {"a": 1}, "name": "T"}, merge=True)
    ref.set({"settings": {"b": 2}}, merge=True)
    assert ref.get().to_dict() == {"settings": {"a": 1, "b": 2}, "name": "T"}
    ref.set({"settings": {"a": DELETE_FIELD}}, merge=True)
    assert ref.get().to_dict() == {"settings": {"b": 2}, "name": "T"}
    ref.set({"other": 1})  # without merge: replaces the whole document
    assert ref.get().to_dict() == {"other": 1}


def test_update_a_missing_document_raises_not_found(col):
    with pytest.raises(NotFound):
        col.document("nope").update({"a": 1})


def test_filters_each_op_and_missing_fields_never_match(col):
    for i in range(5):
        col.document(f"d{i}").set({"n": i, "s": "pending" if i % 2 else "rejected"})
    col.document("blank").set({"other": 1})
    assert ids(col.where(filter=FieldFilter("n", "==", 2))) == ["d2"]
    assert ids(col.where(filter=FieldFilter("n", "<", 2))) == ["d0", "d1"]
    assert ids(col.where(filter=FieldFilter("n", "<=", 1))) == ["d0", "d1"]
    assert ids(col.where(filter=FieldFilter("n", ">", 3))) == ["d4"]
    assert ids(col.where(filter=FieldFilter("n", ">=", 3))) == ["d3", "d4"]
    assert ids(col.where(filter=FieldFilter("s", "in", ["pending"]))) == ["d1", "d3"]
    assert ids(col.where(filter=FieldFilter("s", "==", "pending")).where(filter=FieldFilter("n", ">", 1))) == ["d3"]


def test_booleans_filter_like_firestore(col):
    col.document("a").set({"shared": True})
    col.document("b").set({"shared": False})
    assert ids(col.where(filter=FieldFilter("shared", "==", False))) == ["b"]
    assert ids(col.where(filter=FieldFilter("shared", "==", True))) == ["a"]


def test_order_by_leaves_out_documents_without_the_field(col):
    col.document("a").set({"t": 2})
    col.document("b").set({"t": 1})
    col.document("c").set({"x": 1})
    assert ids(col.order_by("t")) == ["b", "a"]
    assert ids(col.order_by("t", direction=Query.DESCENDING)) == ["a", "b"]


def test_order_limit_and_count(col):
    for i in range(7):
        col.document(f"d{i}").set({"n": i, "even": i % 2 == 0})
    assert ids(col.order_by("n", direction=Query.DESCENDING).limit(3)) == ["d6", "d5", "d4"]
    assert col.count().get()[0][0].value == 7
    assert col.where(filter=FieldFilter("even", "==", True)).count().get()[0][0].value == 4
    assert col.limit(2).count().get()[0][0].value == 2
    assert len(col.select(["n"]).get()) == 7


def test_in_with_empty_and_long_lists(col):
    for i in range(50):
        col.document(f"d{i:02}").set({"k": f"k{i}"})
    assert ids(col.where(filter=FieldFilter("k", "in", []))) == []
    assert len(ids(col.where(filter=FieldFilter("k", "in", [f"k{i}" for i in range(45)])))) == 45


def test_datetimes_compare_in_utc_whatever_their_zone(col):
    base = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)
    col.document("utc").set({"at": base})  # 12:00 UTC
    col.document("brt").set({"at": datetime(2026, 12, 2, 10, 0, tzinfo=timezone(timedelta(hours=-3)))})  # 13:00 UTC
    col.document("naive").set({"at": datetime(2026, 12, 2, 11, 0)})  # read as 11:00 UTC
    assert ids(col.order_by("at")) == ["naive", "utc", "brt"]
    assert ids(col.where(filter=FieldFilter("at", ">=", base))) == ["brt", "utc"]
    assert ids(col.where(filter=FieldFilter("at", ">", base.astimezone(timezone(timedelta(hours=5)))))) == ["brt"]
    got = col.document("brt").get().to_dict()["at"]
    assert got == base + timedelta(hours=1) and got.tzinfo is not None and got.utcoffset() == timedelta(0)
    col.document("list").set({"media": [{"created_at": base}]})
    assert col.document("list").get().to_dict()["media"][0]["created_at"] == base


def test_array_union_remove_and_increment(col):
    at = datetime(2026, 12, 2, tzinfo=UTC)
    ref = col.document("d")
    ref.set({"media": [{"file": "a", "at": at}], "ai_cost": 0.5})
    ref.update({"media": ArrayUnion([{"file": "b", "at": at}, {"file": "a", "at": at}])})
    assert [m["file"] for m in ref.get().to_dict()["media"]] == ["a", "b"]
    ref.update({"media": ArrayRemove([{"file": "a", "at": at}])})
    assert [m["file"] for m in ref.get().to_dict()["media"]] == ["b"]
    ref.update({"ai_cost": Increment(0.25)})
    ref.update({"new": Increment(2)})
    assert ref.get().to_dict()["ai_cost"] == 0.75 and ref.get().to_dict()["new"] == 2


def test_people_never_see_each_other(client):
    a = client.collection("users").document("a").collection("drafts")
    b = client.collection("users").document("b").collection("drafts")
    a.document("same").set({"who": "a"})
    b.document("same").set({"who": "b"})
    assert a.document("same").get().to_dict() == {"who": "a"}
    assert ids(b) == ["same"] and b.count().get()[0][0].value == 1
    assert client.collection("drafts").count().get()[0][0].value == 0  # top level is its own space


def test_post_seq_transaction_under_two_threads(client):
    ref = client.collection("users").document("u1")
    seen, lock = [], threading.Lock()

    @docs.transactional
    def bump(tx):
        n = int((ref.get(transaction=tx).to_dict() or {}).get("post_seq", 0)) + 1
        tx.set(ref, {"post_seq": n}, merge=True)
        return n

    def work():
        for _ in range(50):
            n = bump(client.transaction())
            with lock:
                seen.append(n)

    threads = [threading.Thread(target=work) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(seen) == list(range(1, 101))
    assert ref.get().to_dict()["post_seq"] == 100


def test_a_failed_transaction_writes_nothing(client):
    ref = client.collection("oauthStates").document("s")
    ref.set({"uid": "u1"})

    @docs.transactional
    def take(tx):
        tx.delete(ref)
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError):
        take(client.transaction())
    assert ref.get().exists


@pytest.mark.parametrize("run", range(5))  # fresh files: the first connections race too
def test_two_threads_write_at_once(tmp_path, run):
    client = docs.Client(tmp_path / f"{run}.db")
    errors = []

    def writer(name):
        c = client.collection("users").document("u1").collection(name)
        try:
            for i in range(200):
                c.document(f"d{i}").set({"i": i})
                c.document(f"d{i}").update({"i": Increment(1)})
        except sqlite3.OperationalError as e:  # "database is locked" would land here
            errors.append(e)

    threads = [threading.Thread(target=writer, args=(n,)) for n in ("jobRuns", "drafts")]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    assert client.collection("users").document("u1").collection("drafts").count().get()[0][0].value == 200


def test_batch_commits_together(client):
    c = client.collection("users").document("u1").collection("products")
    c.document("old").set({"a": 1})
    batch = client.batch()
    batch.set(c.document("p1"), {"a": 1})
    batch.set(c.document("p2"), {"a": 2}, merge=True)
    batch.update(c.document("p1"), {"b": 2})
    batch.delete(c.document("old"))
    assert ids(c) == ["old"]  # nothing written before commit
    batch.commit()
    assert ids(c) == ["p1", "p2"] and c.document("p1").get().to_dict() == {"a": 1, "b": 2}


def test_get_all_and_list_documents_and_recursive_delete(client):
    users = client.collection("users")
    for uid in ("u1", "u2"):
        users.document(uid).set({"email": f"{uid}@x"})
        users.document(uid).collection("drafts").document("d").set({"a": 1})
        users.document(uid).collection("posts").document("1").set({"a": 1})
    drafts = users.document("u1").collection("drafts")
    got = list(client.get_all([drafts.document("d"), drafts.document("missing")]))
    assert [(s.id, s.exists) for s in got] == [("d", True), ("missing", False)]
    assert sorted(r.id for r in users.list_documents()) == ["u1", "u2"]
    client.recursive_delete(users.document("u1"))
    assert [r.id for r in users.list_documents()] == ["u2"]
    assert ids(drafts) == [] and ids(users.document("u2").collection("posts")) == ["1"]


def test_field_and_collection_names_from_requests_are_refused(col, client):
    with pytest.raises(ValueError):
        ids(col.where(filter=FieldFilter("a') OR 1=1 --", "==", 1)))
    with pytest.raises(ValueError):
        ids(col.order_by("a;drop"))
    with pytest.raises(ValueError):
        client.collection("x; DROP TABLE users")


def test_new_ids_look_like_firestore_ids(col):
    made = {col.document().id for _ in range(20)}
    assert len(made) == 20 and all(re.fullmatch(r"[A-Za-z0-9]{20}", i) for i in made)


def test_ensure_schema_creates_tables_and_indexes(client, tmp_path):
    client.ensure_schema([("drafts", (("status", "ASCENDING"), ("created_at", "DESCENDING")))])
    con = sqlite3.connect(tmp_path / "t.db")
    names = {r[0] for r in con.execute("SELECT name FROM sqlite_master")}
    assert set(docs.TABLES) <= names
    assert any(n.startswith("ix_drafts_") for n in names)
    assert con.execute("PRAGMA journal_mode").fetchone()[0] == "wal"


def test_create_refuses_an_existing_document(col):
    col.document("d").create({"a": 1})
    with pytest.raises(docs.AlreadyExists):
        col.document("d").create({"a": 2})
    assert col.document("d").get().to_dict() == {"a": 1}


def test_a_failed_first_write_leaves_the_table_usable(client):
    fresh = client.collection("users").document("u1").collection("posts")
    with pytest.raises(NotFound):
        fresh.document("x").update({"a": 1})  # the table is created inside a transaction that rolls back
    assert ids(fresh) == []
    fresh.document("y").set({"a": 1})
    assert ids(fresh) == ["y"]


def test_strings_that_look_like_times_stay_strings(col):
    text = datetime(2026, 12, 3, 22, 0, 0, 123456, tzinfo=UTC).isoformat()
    col.document("d").set({"at": text, "when": datetime(2026, 12, 3, tzinfo=UTC)})
    got = col.document("d").get().to_dict()
    assert got["at"] == text and isinstance(got["when"], datetime)


def test_a_failed_commit_releases_the_write_lock(tmp_path):
    client = docs.Client(tmp_path / "c.db")
    real = client._raw()

    class FailingCommit:  # stands in for a full disk at COMMIT time
        def __getattr__(self, name):
            return getattr(real, name)

        def execute(self, sql, *args):
            if sql == "COMMIT":
                raise sqlite3.OperationalError("database or disk is full")
            return real.execute(sql, *args)

    client._local.conn = FailingCommit()
    with pytest.raises(sqlite3.OperationalError):
        client.collection("t").document("a").set({"a": 1})
    assert not real.in_transaction
    other = docs.Client(tmp_path / "c.db")
    other._raw().execute("PRAGMA busy_timeout=200")
    other.collection("t").document("b").set({"b": 1})  # would wait and fail if the lock were still held
