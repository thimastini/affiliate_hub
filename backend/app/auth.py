"""Who is calling: the Firestore client and the signed-in person's store.

Sign-in itself (Firebase session cookies) arrives in Task 10; until then every API call is refused.
"""

from functools import lru_cache

from fastapi import HTTPException
from google.cloud import firestore

from app.store import Db


@lru_cache
def get_firestore() -> firestore.Client:
    """The project comes from GOOGLE_CLOUD_PROJECT; FIRESTORE_EMULATOR_HOST points it at the emulator."""
    return firestore.Client()


def current_db() -> Db:
    raise HTTPException(401, "sign in first")
