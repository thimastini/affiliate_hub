from typing import TYPE_CHECKING

from app.config import Settings
from app.connectors.base import Connector
from app.connectors.fixture import FixtureConnector

if TYPE_CHECKING:
    from app.store import Db


def shares_keys(db: "Db | None") -> bool:
    """The Shopee keys and Telegram channel in .env belong to the first allowed email; everyone else saves their own."""
    from app.services.bio import page_owner

    return db is None or db.uid == page_owner(db.client)


def get_connector(settings: Settings, db: "Db | None" = None) -> Connector:
    from app.services import shopee  # the person's own keys, else the owner's .env keys

    found = shopee.keys(db, settings)
    if found:
        from app.connectors.shopee import ShopeeConnector

        return ShopeeConnector(*found)
    return FixtureConnector()
