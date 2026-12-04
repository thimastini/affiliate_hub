import logging
from datetime import datetime, time, timedelta

from app.services.copywriter import write_copy
from app.store import Db, catalog, categories, drafts, posts
from app.store.records import Draft
from app.store.users import DEFAULT_DRAFTS_PER_DAY, user
from app.timeutil import SP, now_utc, to_sp

log = logging.getLogger(__name__)

CHANNEL = "telegram"
# Cooldown: a product isn't drafted again until this long after its last draft or simulated post, so one audience
# doesn't get the same product twice in a row (Shopee's terms ban duplicate content to the same audience).
# A product that really went out is never drafted again automatically; the person can still draft it by hand.
REPOST_AFTER = timedelta(days=14)
MIN_SCORE = 0.3  # a category whose next product scores lower passes its turn: no weak drafts


def build_drafts(db: Db, program: str | None = None, llm=None, now: datetime | None = None) -> int:
    """Up to drafts_per_day drafts a day in total; enabled categories take turns offering their next best product."""
    now = now or now_utc()
    today = datetime.combine(to_sp(now).date(), time(0), tzinfo=SP)
    remaining = user(db).get("drafts_per_day", DEFAULT_DRAFTS_PER_DAY) - drafts.created_since(db, today)
    if remaining <= 0:
        log.info("Today's drafts are all made")
        return 0
    recent = (drafts.recent_product_ids(db, now - REPOST_AFTER) | drafts.waiting_product_ids(db)
              | posts.product_ids_since(db, now - REPOST_AFTER) | set(posts.last_published(db)))
    queues = []
    for category in categories.of(db, enabled_only=True):
        best = catalog.best_unposted(db, category.id, recent, remaining)
        queues.append([p for p in best if p.score >= MIN_SCORE and (program is None or p.program == program)])
    picked = []
    while len(picked) < remaining and any(queues):
        for q in queues:
            if q and len(picked) < remaining:
                picked.append(q.pop(0))
    new = [drafts.save(db, Draft(id="", product_id=p.id, channel=CHANNEL, text=p.title, image_url=p.image_url,
                                 created_at=now)) for p in picked]  # drafts exist before any slow model call
    log.info("%d drafts to make today: picked %d products", remaining, len(picked))
    for draft in new:
        log.info("Writing the text for “%s”", draft.text[:80])
        write_copy(db, draft, llm, now=now)
    return len(new)
