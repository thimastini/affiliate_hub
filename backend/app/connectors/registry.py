from typing import TYPE_CHECKING

from app.config import Settings
from app.connectors.base import Connector
from app.connectors.fixture import FixtureConnector

if TYPE_CHECKING:
    from app.store import Db


def shares_keys(db: "Db | None") -> bool:
    """Phase 1 has one set of keys in .env (Shopee, Telegram, Pinterest): they belong to the first allowed email."""
    from app.services.bio import page_owner

    return db is None or db.uid == page_owner(db.client)


def get_connector(settings: Settings, db: "Db | None" = None) -> Connector:
    if settings.shopee_app_id and settings.shopee_app_secret and shares_keys(db):
        from app.connectors.shopee import ShopeeConnector

        return ShopeeConnector(settings.shopee_app_id, settings.shopee_app_secret)
    return FixtureConnector()
