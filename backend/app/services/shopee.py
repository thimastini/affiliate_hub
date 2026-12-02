"""Each person's own Shopee affiliate keys (App ID and secret from the Shopee affiliate Open API page).

The affiliate links and commissions belong to whoever's keys made them, so each person needs their own. The
keys in .env (phase 1) stay the owner's: the first allowed email uses them until they save their own.
Keys are tested with one search before they're saved, and the secret is never returned by the API.
"""

import httpx

from app.config import Settings
from app.connectors.registry import shares_keys
from app.connectors.shopee import ShopeeConnector, ShopeeError
from app.store import Db
from app.store.users import get_secret, put_secret

SECRET = "shopee_keys"
TEST_KEYWORD = "celular"


class ShopeeKeysError(Exception):
    pass


def keys(db: "Db | None", settings: Settings) -> tuple[str, str] | None:
    own = get_secret(db, SECRET) if db is not None else {}
    if own.get("app_id") and own.get("secret"):
        return own["app_id"], own["secret"]
    if settings.shopee_app_id and settings.shopee_app_secret and shares_keys(db):
        return settings.shopee_app_id, settings.shopee_app_secret
    return None


def status(db: Db, settings: Settings) -> dict:
    own = get_secret(db, SECRET)
    if own.get("app_id"):
        return {"source": "own", "app_id": own["app_id"]}  # the App ID is shown so people recognize it; never the secret
    if keys(db, settings):
        return {"source": "server", "app_id": None}
    return {"source": None, "app_id": None}


def save_keys(db: Db, app_id: str, secret: str, client: httpx.Client | None = None) -> None:
    app_id, secret = app_id.strip(), secret.strip()
    if not app_id or not secret:
        raise ShopeeKeysError("Preencha o App ID e a chave secreta.")
    try:
        ShopeeConnector(app_id, secret, client=client, sleep=lambda _: None).fetch_offers(TEST_KEYWORD, 1)
    except (ShopeeError, httpx.HTTPError) as exc:
        raise ShopeeKeysError(f"A Shopee recusou essas chaves: {exc}") from exc
    put_secret(db, SECRET, {"app_id": app_id, "secret": secret})


def remove_keys(db: Db) -> None:
    put_secret(db, SECRET, None)
