from contextlib import asynccontextmanager
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi import FastAPI

from app.api import drafts, health, jobs, overview, posts, products
from app.api import settings as settings_api
from app.config import get_settings

BACKEND_DIR = Path(__file__).resolve().parent.parent


def run_migrations() -> None:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    command.upgrade(cfg, "head")


def create_app(*, start_scheduler: bool = True, migrate: bool = True) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if migrate:
            from app.db import SessionLocal
            from app.models import seed_defaults

            run_migrations()
            with SessionLocal() as s:
                seed_defaults(s)
        settings = get_settings()
        if start_scheduler and settings.scheduler_enabled:
            from app.db import SessionLocal
            from app.scheduler import build_scheduler

            app.state.scheduler = build_scheduler(SessionLocal, settings)
            app.state.scheduler.start()
        yield
        if app.state.scheduler:
            app.state.scheduler.shutdown(wait=False)

    app = FastAPI(title="Affiliate Hub", lifespan=lifespan)
    app.state.scheduler = None
    for router in (health, overview, products, drafts, posts, jobs, settings_api):
        app.include_router(router.router, prefix="/api")
    return app
