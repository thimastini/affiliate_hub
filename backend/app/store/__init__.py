from app.store.base import Db
from app.store import users  # noqa: F401  (registers its queries; see base.INDEXES)

__all__ = ["Db"]
