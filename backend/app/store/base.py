"""Firestore for one person at a time.

Every record lives under users/{uid}, so code that holds a Db can only reach that person's data.
Firestore has no decimal type: money and rates are stored as tagged strings and read back as Decimal.
Times are stored as UTC timestamps and read back timezone-aware.
"""

import re
from datetime import UTC, datetime
from decimal import Decimal

from google.cloud import firestore

DEC = "$dec"
# Composite queries the store runs, as (collection, ((field, order), ...)). Each store module adds its
# own; a test checks every one is in firestore.indexes.json (the emulator doesn't enforce indexes).
INDEXES: list[tuple[str, tuple[tuple[str, str], ...]]] = []


_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}")


def valid_id(value: str | None) -> bool:
    """A document ID the hub makes (auto IDs, "<program>_<id>"); "..", "__x__" or "a/b" would make Firestore raise."""
    return bool(value) and _ID.fullmatch(value) is not None


def index(collection: str, *fields: tuple[str, str]) -> None:
    INDEXES.append((collection, tuple(fields)))


def encode(value):
    if isinstance(value, Decimal):
        return {DEC: str(value)}
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    if isinstance(value, dict):
        return {k: encode(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [encode(v) for v in value]
    return value


def decode(value):
    if isinstance(value, dict):
        if set(value) == {DEC}:
            return Decimal(value[DEC])
        return {k: decode(v) for k, v in value.items()}
    if isinstance(value, datetime):
        return datetime.fromtimestamp(value.timestamp(), UTC)  # drop the nanosecond subclass
    if isinstance(value, list):
        return [decode(v) for v in value]
    return value


class Db:
    """One person's slice of Firestore."""

    def __init__(self, client: firestore.Client, uid: str):
        self.client, self.uid = client, uid

    def user_ref(self) -> firestore.DocumentReference:
        return self.client.collection("users").document(self.uid)

    def col(self, name: str) -> firestore.CollectionReference:
        return self.user_ref().collection(name)

    def next_post_number(self) -> int:
        """Post numbers count up per person (the link page's "#n" and the tracked sub-ID)."""
        ref = self.user_ref()

        @firestore.transactional
        def bump(tx) -> int:
            snap = ref.get(transaction=tx)
            n = int((snap.to_dict() or {}).get("post_seq", 0)) + 1
            tx.set(ref, {"post_seq": n}, merge=True)
            return n

        return bump(self.client.transaction())
