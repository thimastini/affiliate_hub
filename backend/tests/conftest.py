import os

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import get_session, get_session_factory
from app.models import Base, seed_defaults


@pytest.fixture(autouse=True)
def _reset_llm_process_state():
    """Cooldowns and free-call pacing are process-wide; tests must not see each other's."""
    from app.llm import openrouter
    from app.services import copywriter

    copywriter.COOLDOWNS.clear()
    openrouter._last_free_call[0] = 0.0
    yield
    copywriter.COOLDOWNS.clear()


@pytest.fixture
def engine():
    eng = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    return eng


@pytest.fixture
def session_factory(engine):
    return sessionmaker(engine, expire_on_commit=False)


@pytest.fixture
def session(session_factory):
    with session_factory() as s:
        seed_defaults(s)
        yield s


@pytest.fixture
def client(session_factory, session, db):
    from app.auth import current_db, get_firestore
    from app.store.users import ensure_user

    from app.main import create_app

    ensure_user(db.client, db.uid, "u1@example.com", "Test")
    app = create_app(start_scheduler=False, migrate=False)
    app.dependency_overrides[current_db] = lambda: db
    app.dependency_overrides[get_firestore] = lambda: db.client

    def _session():
        with session_factory() as s:
            yield s

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_session_factory] = lambda: session_factory
    # Run "run now" jobs inline so tests are deterministic.
    app.state.run_in_background = lambda fn, *args: fn(*args)
    with TestClient(app) as c:
        yield c


EMULATOR_PROJECT = "demo-fid-affiliate-hub"


@pytest.fixture
def fs():
    """Firestore on the local emulator, wiped before each test. Never the real project."""
    host = os.environ.get("FIRESTORE_EMULATOR_HOST")
    if not host:
        pytest.exit("run the tests under the Firebase emulators: see docs/superpowers/plans/2026-12-02-phase1-firestore-login.md")
    from google.cloud import firestore

    httpx.delete(f"http://{host}/emulator/v1/projects/{EMULATOR_PROJECT}/databases/(default)/documents").raise_for_status()
    return firestore.Client(project=EMULATOR_PROJECT)


@pytest.fixture
def db(fs):
    """One person's store: everything a test writes through it lives under users/u1."""
    from app.store import Db

    return Db(fs, "u1")


@pytest.fixture
def person(db):
    """The store of a signed-up person: their user doc and the default niche."""
    from app.store.users import ensure_user

    ensure_user(db.client, db.uid, "u1@example.com", "Test")
    return db
