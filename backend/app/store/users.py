"""People, their settings and secrets, and the connect flows' one-use login states.

Settings (AI, posting hours, schedules, switches, link-page profile) are map fields on users/{uid}
under "settings". Secrets and tokens live in users/{uid}/private/{name}, which the API never returns.
"""

import time

from app.store.docs import AlreadyExists
from app.store import docs
from app.store.docs import FieldFilter

from app.store.base import Db, decode, encode
from app.store.categories import DEFAULTS, TOP

DEFAULT_DRAFTS_PER_DAY = 5
# A new person starts with the Shopee affiliate program's categories, two concrete searches each: specific
# products find better offers than a category name, and two keep the daily search near 100 Shopee calls (16 × 2 × up to 3 pages).
STATE_TTL = 15 * 60  # seconds a connect attempt stays valid


# Links are tracked as <channel>-<number>; the Firestore-era posts used numbers below this, and an old link's
# orders must never be credited to a new post with the same number.
FIRST_POST_NUMBER = 1000


# New accounts start with every integration off until the person turns it on; TikTok's own switch already starts off.
# Accounts made before this have no saved switches and stay on (services/integrations.enabled).
OFF_AT_START = {"integrations": dict.fromkeys(
    ("shopee", "telegram", "pinterest", "instagram", "facebook", "threads", "youtube"), False)}


def ensure_user(client: docs.Client, uid: str, email: str, name: str | None) -> None:
    """Create the person on first sign-in; later sign-ins only refresh the email and name."""
    ref = client.collection("users").document(uid)
    try:  # create() fails if the doc exists, so two tabs signing in at once make one person and one set of categories
        ref.create({"email": email, "name": name, "post_seq": FIRST_POST_NUMBER - 1, "drafts_per_day": DEFAULT_DRAFTS_PER_DAY,
                    "settings": OFF_AT_START})
    except AlreadyExists:
        ref.set({"email": email, "name": name}, merge=True)
        return
    batch = client.batch()
    for cat_id in DEFAULTS:
        batch.set(ref.collection("categories").document(cat_id), {"enabled": True, "subcategories": TOP.get(cat_id, []), "keywords": []})
    batch.commit()


def all_uids(client: docs.Client) -> list[str]:
    return sorted(doc.id for doc in client.collection("users").list_documents())


def user(db: Db) -> dict:
    return decode(db.user_ref().get().to_dict() or {})


def update_user(db: Db, fields: dict) -> None:
    db.user_ref().set(encode(fields), merge=True)


def get_setting(db: Db, key: str, default: dict | None = None) -> dict:
    value = (user(db).get("settings") or {}).get(key)
    return dict(value) if value is not None else dict(default or {})


def put_setting(db: Db, key: str, value: dict | None) -> None:
    db.user_ref().set({"settings": {key: docs.DELETE_FIELD if value is None else encode(value)}}, merge=True)


def get_secret(db: Db, name: str) -> dict:
    return decode(db.col("private").document(name).get().to_dict() or {})


def put_secret(db: Db, name: str, value: dict | None) -> None:
    ref = db.col("private").document(name)
    if value is None:
        ref.delete()
    else:
        ref.set(encode(value))


def put_oauth_state(client: docs.Client, state: str, uid: str, provider: str) -> None:
    client.collection("oauthStates").document(state).set({"uid": uid, "provider": provider, "at": time.time()})


def take_oauth_state(client: docs.Client, state: str, provider: str) -> str | None:
    """The person a connect attempt belongs to. One use only: the state is gone after this call."""
    if not state:
        return None
    ref = client.collection("oauthStates").document(state)

    @docs.transactional
    def take(tx) -> dict | None:  # read and delete together: a double submit can't use it twice
        data = ref.get(transaction=tx).to_dict()
        tx.delete(ref)
        return data

    data = take(client.transaction())
    if not data or data.get("provider") != provider or time.time() - data.get("at", 0) > STATE_TTL:
        return None
    return data.get("uid")


def delete_old_oauth_states(client: docs.Client, before: float) -> int:
    """Connect attempts nobody finished (they expire after 15 minutes anyway)."""
    old = list(client.collection("oauthStates").where(filter=FieldFilter("at", "<", before)).limit(400).stream())
    batch = client.batch()
    for snap in old:
        batch.delete(snap.reference)
    if old:
        batch.commit()
    return len(old)
