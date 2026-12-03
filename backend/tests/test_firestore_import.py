"""The one-time copy of Firestore's data into SQLite at the first start."""

from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from app.config import Settings
from app.store import Db, docs, drafts, firestore_import, posts
from app.store.users import user


class Snap:
    def __init__(self, ref, data):
        self.reference, self.id, self._data = ref, ref.id, data

    @property
    def exists(self):
        return self._data is not None

    def to_dict(self):
        return self._data


class Ref:
    def __init__(self, store, path):
        self.store, self.path, self.id = store, path, path.rsplit("/", 1)[-1]

    def get(self):
        return Snap(self, self.store.data.get(self.path))

    def collections(self):
        names = {p[len(self.path) + 1:].split("/")[0] for p in self.store.data if p.startswith(self.path + "/")}
        return [Col(self.store, f"{self.path}/{n}") for n in sorted(names)]


class Col:
    def __init__(self, store, path):
        self.store, self.path, self.id = store, path, path.rsplit("/", 1)[-1]

    def _docs(self):
        depth = self.path.count("/") + 1
        return sorted({"/".join(p.split("/")[:depth + 1]) for p in self.store.data
                       if p.startswith(self.path + "/")})

    def stream(self):
        self.store.streams += 1
        if self.store.fail_at == self.store.streams:
            raise RuntimeError("429 Quota exceeded")
        return [Snap(Ref(self.store, p), self.store.data[p]) for p in self._docs() if p in self.store.data]

    def list_documents(self):
        return [Ref(self.store, p) for p in self._docs()]


class FakeFirestore:
    """Documents by path, the way firebase-admin reads them (aware datetimes, Decimal tags)."""

    def __init__(self, data, fail_at=None):
        self.data, self.fail_at, self.streams = data, fail_at, 0

    def collections(self):
        return [Col(self, n) for n in sorted({p.split("/")[0] for p in self.data})]

    def collection(self, name):
        return Col(self, name)


BRT = timezone(timedelta(hours=-3))
SOURCE = {
    "users/u1": {"email": "u1@example.com", "name": "Ana", "post_seq": 7, "drafts_per_day": 5,
                 "settings": {"publish_live": True}},
    "users/u1/drafts/d1": {"product_id": "shopee_1", "channel": "telegram", "text": "t", "status": "published",
                           "price_override": {"$dec": "19.90"}, "media": [{"file": "a.jpg", "kind": "photo"}],
                           "created_at": datetime(2026, 12, 2, 9, 0, tzinfo=BRT), "shared": True},
    "users/u1/posts/7": {"draft_id": "d1", "channel": "telegram", "published_at": datetime(2026, 12, 2, 13, tzinfo=UTC)},
    "users/u2/drafts/d9": {"product_id": "shopee_2", "channel": "telegram", "text": "x"},  # no user doc of its own
    "shopee_categories/100636": {"name": "Casa", "parent_id": None},
}


@pytest.fixture
def target(tmp_path):
    return docs.Client(tmp_path / "hub.db")


def test_every_document_lands_in_its_table_with_its_id(target):
    firestore_import.copy(FakeFirestore(dict(SOURCE)), target)
    db = Db(target, "u1")
    d = drafts.get(db, "d1")
    assert d.price_override == Decimal("19.90") and d.media == [{"file": "a.jpg", "kind": "photo"}]
    assert d.created_at == datetime(2026, 12, 2, 12, 0, tzinfo=UTC) and d.status == "published"
    assert posts.get(db, 7).draft_id == "d1"
    assert user(db)["post_seq"] == 7 and user(db)["settings"] == {"publish_live": True}
    assert db.next_post_number() == 8
    assert drafts.get(Db(target, "u2"), "d9") is not None
    assert target.collection("shopee_categories").document("100636").get().to_dict() == {"name": "Casa", "parent_id": None}


def test_counts_are_returned_per_table(target):
    counts = firestore_import.copy(FakeFirestore(dict(SOURCE)), target)
    assert counts == {"users": 1, "drafts": 2, "posts": 1, "shopee_categories": 1}


def test_a_failed_copy_leaves_the_file_empty(target):
    with pytest.raises(RuntimeError):
        firestore_import.copy(FakeFirestore(dict(SOURCE), fail_at=3), target)
    for table in docs.TABLES:
        assert target.collection(table).count().get()[0][0].value == 0
    assert target.collection("users").document("u1").collection("drafts").count().get()[0][0].value == 0


def test_import_runs_once_and_only_when_switched_on(target, monkeypatch):
    built = []

    def source():
        built.append(1)
        return FakeFirestore(dict(SOURCE))

    monkeypatch.setattr(firestore_import, "_firestore", source)
    firestore_import.import_if_empty(target, Settings(import_from_firestore=False))
    assert built == [] and not target.collection("users").get()
    firestore_import.import_if_empty(target, Settings(import_from_firestore=True))
    assert built == [1] and [s.id for s in target.collection("users").get()] == ["u1"]
    firestore_import.import_if_empty(target, Settings(import_from_firestore=True))  # a restart: already copied
    assert built == [1]


def test_a_deleted_last_account_is_never_brought_back(target, monkeypatch):
    built = []
    monkeypatch.setattr(firestore_import, "_firestore", lambda: built.append(1) or FakeFirestore(dict(SOURCE)))
    firestore_import.import_if_empty(target, Settings(import_from_firestore=True))
    target.recursive_delete(target.collection("users").document("u1"))  # the only person deletes their account
    firestore_import.import_if_empty(target, Settings(import_from_firestore=True))
    assert built == [1] and not target.collection("users").get()


def test_an_empty_firestore_is_copied_once(target, monkeypatch):
    built = []
    monkeypatch.setattr(firestore_import, "_firestore", lambda: built.append(1) or FakeFirestore({}))
    for _ in range(2):
        firestore_import.import_if_empty(target, Settings(import_from_firestore=True))
    assert built == [1]
