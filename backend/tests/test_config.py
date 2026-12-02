from app.config import Settings


def test_empty_env_values_fall_back_to_defaults(monkeypatch):
    """A .env copied from .env.example has empty lines like DATA_DIR=; they must not override defaults."""
    monkeypatch.setenv("DATA_DIR", "")
    monkeypatch.setenv("SHOPEE_APP_ID", "")
    settings = Settings(_env_file=None)
    assert settings.data_dir == "./data"
    assert settings.shopee_app_id is None
