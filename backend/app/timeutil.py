from datetime import UTC, datetime
from zoneinfo import ZoneInfo

SP = ZoneInfo("America/Sao_Paulo")


def now_utc() -> datetime:
    return datetime.now(UTC)


def as_utc(dt: datetime) -> datetime:
    """SQLite drops tzinfo; values stored by this app are always UTC."""
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def to_sp(dt: datetime) -> datetime:
    return as_utc(dt).astimezone(SP)
