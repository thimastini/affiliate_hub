import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import get_session, get_session_factory
from app.main import create_app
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
def client(session_factory, session):
    app = create_app(start_scheduler=False, migrate=False)

    def _session():
        with session_factory() as s:
            yield s

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_session_factory] = lambda: session_factory
    # Run "run now" jobs inline so tests are deterministic.
    app.state.run_in_background = lambda fn, *args: fn(*args)
    with TestClient(app) as c:
        yield c
