"""The slice of the Firestore client API the store uses, on one local SQLite file.

Each collection is a table of (uid, id, data JSON). Top-level collections use uid "", and
users/{uid}/<name> is table <name> with that uid, so one person's rows never mix with another's.
Datetimes are stored as fixed-format UTC strings ending in Z, so comparing and sorting them as text is comparing
times; Python's isoformat() never ends in Z, so strings the code stores stay strings.
A field missing from a document never matches a filter, and order_by leaves such documents out, as in Firestore.
"""

import json
import re
import secrets
import sqlite3
import string
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from google.api_core.exceptions import AlreadyExists, NotFound  # what callers already catch

__all__ = ["DELETE_FIELD", "AlreadyExists", "ArrayRemove", "ArrayUnion", "Client", "FieldFilter", "Increment", "NotFound", "Query",
           "transactional"]

TABLES = ("products", "drafts", "posts", "conversions", "jobRuns", "jobs", "llmCalls", "categories", "niches",
          "private", "users", "shopee_categories", "oauthStates")
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]*")
_FIELD = re.compile(r"[A-Za-z0-9_]+(\.[A-Za-z0-9_]+)*")
_TIME = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{6}Z")  # shortcut: a stored string in exactly this shape reads back as a time; tag times if one ever must stay text
_ID_CHARS = string.ascii_letters + string.digits
_OPS = {"==": "=", "<": "<", "<=": "<=", ">": ">", ">=": ">="}


class _Delete:
    def __repr__(self):
        return "DELETE_FIELD"


DELETE_FIELD = _Delete()


class ArrayUnion:
    def __init__(self, values):
        self.values = list(values)


class ArrayRemove:
    def __init__(self, values):
        self.values = list(values)


class Increment:
    def __init__(self, value):
        self.value = value


class FieldFilter:
    def __init__(self, field_path: str, op_string: str, value):
        if op_string not in _OPS and op_string != "in":
            raise ValueError(f"unsupported filter {op_string!r}")
        self.field, self.op, self.value = _field(field_path), op_string, value


def _name(name: str) -> str:
    if not _NAME.fullmatch(name):
        raise ValueError(f"bad collection name {name!r}")
    return name


def _field(name: str) -> str:
    if not _FIELD.fullmatch(name):
        raise ValueError(f"bad field name {name!r}")
    return name


def _store(value):
    """A value in its stored form: datetimes become fixed-format UTC strings."""
    if isinstance(value, datetime):
        aware = value if value.tzinfo else value.replace(tzinfo=UTC)
        return aware.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    if isinstance(value, dict):
        return {k: _store(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_store(v) for v in value]
    return value


def _read(value):
    if isinstance(value, str) and _TIME.fullmatch(value):
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=UTC)
    if isinstance(value, dict):
        return {k: _read(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_read(v) for v in value]
    return value


def _apply(base: dict, changes: dict, merge: bool) -> dict:
    """The document after writing these fields: maps merge deeply when merging, sentinels take effect."""
    out = dict(base)
    for key, new in changes.items():
        old = out.get(key)
        if new is DELETE_FIELD:
            out.pop(key, None)
        elif isinstance(new, ArrayUnion):
            items = list(old) if isinstance(old, list) else []
            out[key] = items + [v for v in map(_store, new.values) if v not in items]
        elif isinstance(new, ArrayRemove):
            gone = [_store(v) for v in new.values]
            out[key] = [v for v in old if v not in gone] if isinstance(old, list) else []
        elif isinstance(new, Increment):
            out[key] = (old if isinstance(old, int | float) and not isinstance(old, bool) else 0) + new.value
        elif merge and isinstance(new, dict):
            out[key] = _apply(old if isinstance(old, dict) else {}, new, True)
        else:
            out[key] = _store(new)
    return out


class Snapshot:
    def __init__(self, ref: "DocumentReference", data: dict | None):
        self.reference, self._data = ref, data

    @property
    def id(self) -> str:
        return self.reference.id

    @property
    def exists(self) -> bool:
        return self._data is not None

    def to_dict(self) -> dict | None:
        return None if self._data is None else _read(self._data)

    def get(self, field: str):
        value = self._data
        for part in field.split("."):
            value = value.get(part) if isinstance(value, dict) else None
        return _read(value)


class DocumentReference:
    def __init__(self, client: "Client", table: str, uid: str, doc_id: str):
        self._client, self._table, self._uid, self.id = client, table, uid, doc_id

    def collection(self, name: str) -> "CollectionReference":
        if self._table != "users" or self._uid:
            raise ValueError("only users/{uid} has collections")
        return CollectionReference(self._client, name, self.id)

    def get(self, transaction=None) -> Snapshot:
        return Snapshot(self, self._client._load(self))

    def create(self, data: dict) -> None:
        """Write it only if it doesn't exist yet; AlreadyExists otherwise."""
        self._client._write(self, data, merge=False, create=True)

    def set(self, data: dict, merge: bool = False) -> None:
        self._client._write(self, data, merge)

    def update(self, fields: dict) -> None:
        self._client._write(self, fields, merge=False, update=True)

    def delete(self) -> None:
        self._client._delete(self)


class _Count:
    def __init__(self, value: int):
        self.value = value


class _Aggregation:
    def __init__(self, query: "Query"):
        self._query = query

    def get(self):
        return [[_Count(self._query._count())]]


class Query:
    ASCENDING, DESCENDING = "ASCENDING", "DESCENDING"

    def __init__(self, client: "Client", table: str, uid: str, filters=(), orders=(), limit_to: int | None = None):
        self._client, self._table, self._uid = client, table, uid
        self._filters, self._orders, self._limit = tuple(filters), tuple(orders), limit_to

    def _with(self, **kw) -> "Query":
        args = {"filters": self._filters, "orders": self._orders, "limit_to": self._limit, **kw}
        return Query(self._client, self._table, self._uid, **args)

    def where(self, filter: FieldFilter) -> "Query":  # noqa: A002 (Firestore's keyword)
        return self._with(filters=self._filters + (filter,))

    def order_by(self, field_path: str, direction: str = ASCENDING) -> "Query":
        return self._with(orders=self._orders + ((_field(field_path), direction),))

    def limit(self, count: int) -> "Query":
        return self._with(limit_to=count)

    def select(self, field_paths) -> "Query":
        return self  # whole rows: one person's data is small

    def count(self) -> _Aggregation:
        return _Aggregation(self)

    def _sql(self, columns: str) -> tuple[str, list]:
        where, params = ["uid = ?"], [self._uid]
        for f in self._filters:
            path = f"json_extract(data, '$.{f.field}')"
            if f.op == "in":
                values = [_store(v) for v in f.value]
                where.append(f"{path} IN ({', '.join('?' * len(values))})" if values else "0")
                params += values
            else:
                where.append(f"{path} {_OPS[f.op]} ?")
                params.append(_store(f.value))
        order = []
        for field, direction in self._orders:
            where.append(f"json_type(data, '$.{field}') IS NOT NULL")
            order.append(f"json_extract(data, '$.{field}') {'DESC' if direction == Query.DESCENDING else 'ASC'}")
        last = "DESC" if self._orders and self._orders[-1][1] == Query.DESCENDING else "ASC"
        sql = f'SELECT {columns} FROM "{self._table}" WHERE {" AND ".join(where)} ORDER BY {", ".join(order + [f"id {last}"])}'
        if self._limit is not None:
            sql += " LIMIT ?"
            params.append(self._limit)
        return sql, params

    def _count(self) -> int:
        sql, params = self._sql("1")
        return self._client._conn(self._table).execute(f"SELECT COUNT(*) FROM ({sql})", params).fetchone()[0]

    def stream(self) -> Iterator[Snapshot]:
        sql, params = self._sql("id, data")
        rows = self._client._conn(self._table).execute(sql, params).fetchall()
        for doc_id, data in rows:
            yield Snapshot(DocumentReference(self._client, self._table, self._uid, doc_id), json.loads(data))

    def get(self) -> list[Snapshot]:
        return list(self.stream())


class CollectionReference(Query):
    def __init__(self, client: "Client", name: str, uid: str = ""):
        super().__init__(client, _name(name), uid)

    def document(self, document_id: str | None = None) -> DocumentReference:
        doc_id = document_id or "".join(secrets.choice(_ID_CHARS) for _ in range(20))
        return DocumentReference(self._client, self._table, self._uid, doc_id)

    def list_documents(self) -> list[DocumentReference]:
        rows = self._client._conn(self._table).execute(
            f'SELECT id FROM "{self._table}" WHERE uid = ? ORDER BY id', [self._uid]).fetchall()
        return [self.document(r[0]) for r in rows]


class Batch:
    def __init__(self, client: "Client"):
        self._client, self._ops = client, []

    def set(self, ref: DocumentReference, data: dict, merge: bool = False) -> None:
        self._ops.append(lambda: ref.set(data, merge=merge))

    def update(self, ref: DocumentReference, fields: dict) -> None:
        self._ops.append(lambda: ref.update(fields))

    def delete(self, ref: DocumentReference) -> None:
        self._ops.append(ref.delete)

    def commit(self) -> None:
        with self._client._atomic():
            for op in self._ops:
                op()
        self._ops = []


class Transaction:
    """Writes go straight into the open SQLite transaction; commit or rollback ends it."""

    def __init__(self, client: "Client"):
        self._client = client

    def set(self, ref: DocumentReference, data: dict, merge: bool = False) -> None:
        ref.set(data, merge=merge)

    def update(self, ref: DocumentReference, fields: dict) -> None:
        ref.update(fields)

    def delete(self, ref: DocumentReference) -> None:
        ref.delete()


def transactional(fn: Callable) -> Callable:
    """Run fn(tx) in one write transaction: no other writer runs between its reads and its writes."""

    def run(tx: Transaction, *args, **kwargs):
        with tx._client._atomic():
            return fn(tx, *args, **kwargs)

    return run


class Client:
    def __init__(self, path: str | Path):
        self.path = str(path)
        self._local = threading.local()
        self._tables: set[str] = set()
        # Once, here: switching the journal mode from two threads' first connections at once fails with "locked".
        self._raw().execute("PRAGMA journal_mode=WAL")

    def _raw(self) -> sqlite3.Connection:
        conn = getattr(self._local, "conn", None)
        if conn is None:
            conn = sqlite3.connect(self.path, timeout=5, isolation_level=None)  # autocommit; _atomic opens transactions
            for pragma in ("busy_timeout=5000", "synchronous=NORMAL", "foreign_keys=OFF"):
                conn.execute(f"PRAGMA {pragma}")
            self._local.conn = conn
        return conn

    def _conn(self, table: str) -> sqlite3.Connection:
        conn = self._raw()
        if table not in self._tables:
            conn.execute(f'CREATE TABLE IF NOT EXISTS "{_name(table)}" '
                         "(uid TEXT NOT NULL, id TEXT NOT NULL, data TEXT NOT NULL, PRIMARY KEY (uid, id)) WITHOUT ROWID")
            if not conn.in_transaction:  # a rollback would undo the CREATE: only remember tables that stay
                self._tables.add(table)
        return conn

    @contextmanager
    def _atomic(self):
        conn = self._raw()
        if conn.in_transaction:  # already inside a batch or transaction on this thread
            yield conn
            return
        conn.execute("BEGIN IMMEDIATE")
        try:
            yield conn
            conn.execute("COMMIT")
        except BaseException:  # a failed COMMIT too (a full disk): never leave this thread holding the write lock
            if conn.in_transaction:
                try:
                    conn.execute("ROLLBACK")
                except sqlite3.Error:
                    conn.close()  # closing ends the transaction; the next call opens a fresh connection
                    self._local.conn = None
            raise

    def collection(self, name: str) -> CollectionReference:
        return CollectionReference(self, name)

    def batch(self) -> Batch:
        return Batch(self)

    def transaction(self) -> Transaction:
        return Transaction(self)

    def _load(self, ref: DocumentReference) -> dict | None:
        row = self._conn(ref._table).execute(
            f'SELECT data FROM "{ref._table}" WHERE uid = ? AND id = ?', [ref._uid, ref.id]).fetchone()
        return json.loads(row[0]) if row else None

    def _write(self, ref: DocumentReference, changes: dict, merge: bool, update: bool = False,
               create: bool = False) -> None:
        with self._atomic() as conn:
            self._conn(ref._table)
            old = self._load(ref)
            if update and old is None:
                raise NotFound(f"{ref._table}/{ref.id} not found")
            if create and old is not None:
                raise AlreadyExists(f"{ref._table}/{ref.id} already exists")
            data = _apply((old or {}) if (merge or update) else {}, changes, merge)
            conn.execute(f'INSERT OR REPLACE INTO "{ref._table}" (uid, id, data) VALUES (?, ?, ?)',
                         [ref._uid, ref.id, json.dumps(data, ensure_ascii=False)])

    def _delete(self, ref: DocumentReference) -> None:
        self._conn(ref._table).execute(f'DELETE FROM "{ref._table}" WHERE uid = ? AND id = ?', [ref._uid, ref.id])

    def get_all(self, refs: list[DocumentReference]) -> Iterator[Snapshot]:
        for ref in refs:
            yield ref.get()

    def recursive_delete(self, ref: DocumentReference) -> None:
        """A person's user document and every row of theirs in every table."""
        if ref._table != "users" or ref._uid:
            raise ValueError("only users/{uid} can be deleted recursively")
        with self._atomic() as conn:
            tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
            for table in tables:
                conn.execute(f'DELETE FROM "{table}" WHERE uid = ?', [ref.id])
            self._delete(ref)

    def ensure_schema(self, indexes=()) -> None:
        """Every table, and an index per composite query the store runs: (table, ((field, order), ...))."""
        for table in TABLES:
            self._conn(table)
        conn = self._raw()
        for table, fields in indexes:
            self._conn(table)
            names = [_field(f) for f, _ in fields]
            name = "ix_" + "_".join([table, *names]).replace(".", "_")
            parts = ", ".join(f"json_extract(data, '$.{f}')" for f in names)
            conn.execute(f'CREATE INDEX IF NOT EXISTS "{name}" ON "{table}" (uid, {parts})')
