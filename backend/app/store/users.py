"""People, their settings and secrets, and the connect flows' one-use login states.

Settings (AI, posting hours, schedules, switches, link-page profile) are map fields on users/{uid}
under "settings". Secrets and tokens live in users/{uid}/private/{name}, which the API never returns.
"""

import time

from google.cloud import firestore

from app.store.base import Db, decode, encode

DEFAULT_DRAFTS_PER_DAY = 5
# A new person starts with one niche so the first search has something to look for.
DEFAULT_NICHE = {"name": "Casa e cozinha", "keywords": ["organizador cozinha", "organizador gaveta", "utensílios cozinha"],
                 "enabled": True}
STATE_TTL = 15 * 60  # seconds a connect attempt stays valid


def ensure_user(client: firestore.Client, uid: str, email: str, name: str | None) -> None:
    """Create the person on first sign-in; later sign-ins only refresh the email and name."""
    ref = client.collection("users").document(uid)
    if ref.get().exists:
        ref.set({"email": email, "name": name}, merge=True)
        return
    ref.set({"email": email, "name": name, "post_seq": 0, "drafts_per_day": DEFAULT_DRAFTS_PER_DAY, "settings": {}})
    ref.collection("niches").document().set(DEFAULT_NICHE)


def all_uids(client: firestore.Client) -> list[str]:
    return sorted(doc.id for doc in client.collection("users").list_documents())


def user(db: Db) -> dict:
    return decode(db.user_ref().get().to_dict() or {})


def update_user(db: Db, fields: dict) -> None:
    db.user_ref().set(encode(fields), merge=True)


def get_setting(db: Db, key: str, default: dict | None = None) -> dict:
    value = (user(db).get("settings") or {}).get(key)
    return dict(value) if value is not None else dict(default or {})


def put_setting(db: Db, key: str, value: dict | None) -> None:
    db.user_ref().set({"settings": {key: firestore.DELETE_FIELD if value is None else encode(value)}}, merge=True)


def get_secret(db: Db, name: str) -> dict:
    return decode(db.col("private").document(name).get().to_dict() or {})


def put_secret(db: Db, name: str, value: dict | None) -> None:
    ref = db.col("private").document(name)
    if value is None:
        ref.delete()
    else:
        ref.set(encode(value))


def put_oauth_state(client: firestore.Client, state: str, uid: str, provider: str) -> None:
    client.collection("oauthStates").document(state).set({"uid": uid, "provider": provider, "at": time.time()})


def take_oauth_state(client: firestore.Client, state: str, provider: str) -> str | None:
    """The person a connect attempt belongs to. One use only: the state is gone after this call."""
    if not state:
        return None
    ref = client.collection("oauthStates").document(state)
    data = ref.get().to_dict()
    ref.delete()
    if not data or data.get("provider") != provider or time.time() - data.get("at", 0) > STATE_TTL:
        return None
    return data.get("uid")
