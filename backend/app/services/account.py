"""Deleting a person's account: everything the hub keeps about them, at once.

LGPD (art. 18) gives the right to deletion, and Meta's and YouTube's terms ask for a clear way to get it.
The person's jobs are stopped first, holding their locks, so a job finishing mid-delete can't write the
account back. Posts already published stay on each platform: the person deletes those there.
"""

import logging
import shutil
from pathlib import Path

import httpx
from firebase_admin import auth

from app.auth import firebase_app
from app.config import Settings, get_settings
from app.scheduler import CRONS, JOBS, STATUS, _job_locks, job_id
from app.services import bio, media, meta, tiktok, youtube
from app.store import Db

log = logging.getLogger(__name__)
LOCK_WAIT = 300  # seconds to let a running job (a publish, say) finish first


def delete(db: Db, settings: Settings, client: httpx.Client, scheduler=None) -> None:
    uid = db.uid
    owns_page = bool(get_settings().bio_dir) and bio.page_owner(db.client) == uid
    held = []
    try:
        for name in JOBS:
            if scheduler is not None and scheduler.get_job(job_id(name, uid)):
                scheduler.remove_job(job_id(name, uid))
            lock = _job_locks[(uid, name)]
            if lock.acquire(timeout=LOCK_WAIT):
                held.append(lock)
            STATUS.pop((uid, name), None)
            CRONS.pop((uid, name), None)
        # Platforms first, while the tokens still exist. Each revoke never raises.
        youtube.revoke(db, client)
        tiktok.revoke(db, settings, client)
        meta.revoke(db, client)
        shutil.rmtree(media.media_root(uid), ignore_errors=True)
        bio.items_path(uid).unlink(missing_ok=True)
        db.client.recursive_delete(db.user_ref())
        try:
            auth.delete_user(uid, app=firebase_app())  # also ends every session of theirs
        except auth.UserNotFoundError:
            pass
        if owns_page:  # the public page showed their products and name: leave an empty default page
            bio._owner.clear()
            try:
                bio.publish({"config": {}, "items": []}, Path(get_settings().bio_dir), Path(get_settings().static_dir))
            except Exception:
                log.exception("could not empty the public page after deleting %s", uid)
        log.info("account %s deleted", uid)
    finally:
        for lock in held:
            lock.release()
