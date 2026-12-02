from app.store.base import Db
from app.store import catalog, drafts, posts, users  # noqa: F401  (registers its queries; see base.INDEXES)

__all__ = ["Db"]
