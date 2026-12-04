"""On/off switches for each integration (Ajustes → Integrações).

Shopee starts on. A new account's channels start off (store/users.CHANNELS_OFF_AT_START), like TikTok's always did;
accounts made before that have no saved switch and stay on.

- shopee: off pauses the offer search and the commission import (links in drafts keep working).
- telegram / pinterest / instagram / facebook / threads / youtube: off leaves that channel out of publishing.
- tiktok: its switch lives with its mode in services/tiktok.py.
"""

from app.services import tiktok
from app.store import Db
from app.store.users import get_setting, put_setting, update_user, user

NAMES = ("shopee", "telegram", "pinterest", "instagram", "facebook", "threads", "tiktok", "youtube")


def enabled(db: Db | None, name: str) -> bool:
    if db is None:
        return True
    if name == "tiktok":
        return tiktok.settings(db)["enabled"]
    return bool(get_setting(db, "integrations").get(name, True))


def set_enabled(db: Db, name: str, value: bool) -> None:
    if name not in NAMES:
        raise ValueError(f"unknown integration {name!r}")
    if name == "tiktok":
        tiktok.set_enabled(db, value)
        return
    put_setting(db, "integrations", {**get_setting(db, "integrations"), name: value})


def live(db: Db | None) -> bool:
    """Posts go out for real once the person turns "Publicar de verdade" on in Ajustes; until then they're simulated."""
    return db is not None and bool(user(db).get("publish_live"))


def set_live(db: Db, value: bool) -> None:
    update_user(db, {"publish_live": value})
