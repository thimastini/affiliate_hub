"""Each run's log, for the Rotinas page: what the app's loggers say in the job's thread while it runs.

It also counts what the run changes (products, drafts, posts), so open pages refresh only when something did.

Only the "app" loggers are caught, never the root: httpx logs every request URL at INFO, and Telegram's carries the
bot token. A job runs in one thread (no pools), so a thread-local is enough to know whose run a line belongs to.
"""

import logging
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # the store imports this module
    from app.store.records import JobRun

MAX_LINES = 400  # a run's log is saved with it: this keeps the document small
MAX_CHARS = 400
_current = threading.local()


class _Capture(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        run = getattr(_current, "run", None)
        if run is None or len(run.log) >= MAX_LINES:
            return
        run.log.append({"t": round(max(0.0, record.created - _current.start), 1), "level": record.levelname.lower(),
                      "msg": record.getMessage()[:MAX_CHARS]})


_app = logging.getLogger("app")
_app.addHandler(_Capture())
if _app.level == logging.NOTSET:
    _app.setLevel(logging.INFO)  # the root's WARNING would drop the jobs' progress lines


@contextmanager
def capture(run: "JobRun") -> Iterator[None]:
    """Append what this thread logs to run.log (seconds since the start, level, message) until the block ends."""
    _current.run, _current.start = run, time.time()
    try:
        yield
    finally:
        _current.run = None


def changed() -> None:
    """A job wrote or removed something a page shows; outside a job, nothing happens."""
    run = getattr(_current, "run", None)
    if run is not None:
        run.changes += 1
