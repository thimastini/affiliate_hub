from app.config import Settings
from app.connectors.base import Connector
from app.connectors.fixture import FixtureConnector


def get_connector(settings: Settings) -> Connector:
    if settings.shopee_app_id and settings.shopee_app_secret:
        from app.connectors.shopee import ShopeeConnector

        return ShopeeConnector(settings.shopee_app_id, settings.shopee_app_secret)
    return FixtureConnector()
