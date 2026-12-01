from app.config import Settings


def test_empty_env_values_fall_back_to_defaults(monkeypatch):
    """A .env copied from .env.example has empty lines like DATABASE_URL=; they must not override defaults."""
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("SHOPEE_APP_ID", "")
    settings = Settings(_env_file=None)
    assert settings.database_url == "sqlite:///./data/hub.db"
    assert settings.shopee_app_id is None
