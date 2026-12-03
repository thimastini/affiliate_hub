import pytest
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def _reset_process_state(tmp_path, monkeypatch):
    """Process-wide state (model cooldowns, job status, the page owner) and server folders, fresh per test."""
    from app import scheduler
    from app.config import get_settings
    from app.llm import openrouter
    from app.services import bio, copywriter, meta, pinterest, telegram, threads, youtube
    from app.store import catalog

    copywriter.COOLDOWNS.clear()
    openrouter._last_free_call[0] = 0.0
    scheduler.STATUS.clear()
    scheduler.CRONS.clear()
    bio._owner.clear()
    pinterest._names.clear()
    youtube._names.clear()
    meta._names.clear()
    threads._names.clear()
    telegram._names.clear()
    catalog._searched.clear()
    monkeypatch.setattr(get_settings(), "data_dir", str(tmp_path / "data"))
    monkeypatch.setattr(get_settings(), "media_dir", str(tmp_path / "media"))
    monkeypatch.setattr(get_settings(), "allowed_emails", "u1@example.com")  # the test person owns the link page
    yield
    copywriter.COOLDOWNS.clear()


@pytest.fixture
def client(db):
    from app.auth import current_db, get_db
    from app.main import create_app

    signed_up(db)
    app = create_app(start_scheduler=False)
    app.dependency_overrides[current_db] = lambda: db
    app.dependency_overrides[get_db] = lambda: db.client
    # Run "run now" jobs inline so tests are deterministic.
    app.state.run_in_background = lambda fn, *args: fn(*args)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def fs(tmp_path):
    """A fresh database file per test."""
    from app.store import docs

    return docs.Client(tmp_path / "hub.db")


@pytest.fixture
def db(fs):
    """One person's store: everything a test writes through it lives under users/u1."""
    from app.store import Db

    return Db(fs, "u1")


STARTER_KEYWORDS = ("organizador cozinha", "kit skincare", "cama pet", "body bebê", "garrafa térmica")


def signed_up(db):
    """A person's user doc and default categories, each with one search word so test mode finds sample products."""
    from app.store import categories
    from app.store.records import Category
    from app.store.users import ensure_user

    ensure_user(db.client, db.uid, "u1@example.com", "Test")
    categories.save(db, [Category(id=c, keywords=[k]) for c, k in zip(categories.DEFAULTS, STARTER_KEYWORDS)])
    return db


@pytest.fixture
def person(db):
    """The store of a signed-up person: their user doc and the default categories."""
    return signed_up(db)
