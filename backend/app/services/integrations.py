"""On/off switches for each integration (Ajustes → Integrações). All start on.

- shopee: off pauses the offer search and the commission import (links in drafts keep working).
- telegram / pinterest / instagram / youtube: off leaves that channel out of publishing.
- tiktok: its switch lives with its mode in services/tiktok.py.
"""

from sqlalchemy.orm import Session

from app.models import Setting
from app.services import tiktok

NAMES = ("shopee", "telegram", "pinterest", "instagram", "tiktok", "youtube")


def enabled(session: Session | None, name: str) -> bool:
    if session is None:
        return True
    if name == "tiktok":
        return tiktok.settings(session)["enabled"]
    row = session.get(Setting, "integrations")
    return bool((row.value if row else {}).get(name, True))


def set_enabled(session: Session, name: str, value: bool) -> None:
    if name not in NAMES:
        raise ValueError(f"unknown integration {name!r}")
    if name == "tiktok":
        tiktok.set_enabled(session, value)
        return
    row = session.get(Setting, "integrations")
    current = dict(row.value) if row else {}
    current[name] = value
    if row:
        row.value = current
    else:
        session.add(Setting(key="integrations", value=current))
    session.commit()
