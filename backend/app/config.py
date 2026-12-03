from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

# Seconds a read of an account, channel, Page or board name may take before Ajustes shows it as unknown.
NAME_TIMEOUT = 5


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    shopee_app_id: str | None = None
    shopee_app_secret: str | None = None
    telegram_bot_token: str | None = None
    telegram_channel_id: str | None = None
    openrouter_api_key: str | None = None
    # Pinterest API v5: our own Pinterest app; each person signs in with their own account (OAuth) and picks a
    # board. Sandbox pins are visible only to their owner (safe for testing, even with sample data).
    pinterest_app_id: str | None = None
    pinterest_app_secret: str | None = None
    pinterest_sandbox: bool = True
    # TikTok: our own TikTok app (Login Kit + Content Posting). Its login returns to hub_url.
    tiktok_client_key: str | None = None
    tiktok_client_secret: str | None = None
    # Instagram and Facebook: our own Meta app, one login for both (Facebook Login for Business). The Meta
    # app's ID and secret, and the login configuration's ID (App Dashboard). Its login returns to hub_url.
    meta_app_id: str | None = None
    meta_app_secret: str | None = None
    meta_config_id: str | None = None
    # Threads: the same Meta app's "Access the Threads API" use case, with its own Threads app ID and secret
    # (App Dashboard > Use cases > Threads > Settings). Its login returns to hub_url.
    threads_app_id: str | None = None
    threads_app_secret: str | None = None
    # YouTube Shorts: our own Google Cloud project's OAuth client (Web application). Its login returns to hub_url.
    youtube_client_id: str | None = None
    youtube_client_secret: str | None = None
    hub_url: str = "https://hub.fiders.com.br"
    # Test only: let sample-data posts reach Telegram (point TELEGRAM_CHANNEL_ID at a private chat).
    allow_fixture_publish: bool = False
    scheduler_enabled: bool = True
    static_dir: str = "../frontend/dist"
    # Folder the public link-in-bio page is written to (served read-only by Caddy); empty turns it off.
    bio_dir: str | None = None
    # Folder where Caddy logs clicks on the public page's cards (POST /c/<number>, no IPs); empty: no counts.
    click_log_dir: str | None = None
    # Photos and videos uploaded for drafts (prod: inside the /data volume), under one folder per person.
    media_dir: str = "./data/media"
    # Server-side files that aren't media, such as each person's link-page item list (data_dir/bio/<uid>.json).
    data_dir: str = "./data"
    # The SQLite file holding everything; empty: data_dir/store.db.
    database_path: str | None = None
    # The switch from Firestore: copy its data at the first start (an empty database). Removed after the switch.
    import_from_firestore: bool = False
    # Who may sign in, comma-separated. The first one owns the public link page while there is only one.
    allowed_emails: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
