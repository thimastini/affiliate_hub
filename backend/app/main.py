from contextlib import asynccontextmanager
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from app.api import bio, drafts, health, instagram, integrations, jobs, llm, media, overview, posts, products, tiktok, youtube
from app.api import settings as settings_api
from app.config import get_settings

BACKEND_DIR = Path(__file__).resolve().parent.parent


def run_migrations() -> None:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    command.upgrade(cfg, "head")


def mount_spa(app: FastAPI, static_dir: Path) -> None:
    """Serve the built dashboard; unknown non-API paths get index.html (client-side routes)."""
    if not (static_dir / "index.html").is_file():
        return
    root = static_dir.resolve()

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404, "Not Found")
        try:
            file = (root / path).resolve()
            if path and file.is_file() and file.is_relative_to(root):
                return FileResponse(file)
        except (ValueError, OSError):  # e.g. a NUL byte in the path
            pass
        return FileResponse(root / "index.html")


def create_app(
    *, start_scheduler: bool = True, migrate: bool = True, static_dir: str | None = None
) -> FastAPI:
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
            from app.scheduler import build_scheduler, mark_interrupted_runs, missed_jobs, run_missed
            from app.timeutil import now_utc

            with SessionLocal() as s:
                mark_interrupted_runs(s)
                missed = missed_jobs(s, now_utc())
            app.state.scheduler = build_scheduler(SessionLocal, settings)
            app.state.scheduler.start()
            if missed:  # a deploy or outage swallowed a daily tick: run it once now
                app.state.scheduler.add_job(
                    run_missed, args=[missed, SessionLocal, settings], id="catch_up", next_run_time=now_utc()
                )
        yield
        if app.state.scheduler:
            app.state.scheduler.shutdown(wait=True)  # let a running job (e.g. a publish) finish

    app = FastAPI(title="Affiliate Hub", lifespan=lifespan)
    app.state.scheduler = None
    for router in (health, overview, products, drafts, posts, jobs, settings_api, llm, bio, media, tiktok, instagram, youtube, integrations):
        app.include_router(router.router, prefix="/api")
    mount_spa(app, Path(static_dir or get_settings().static_dir))
    return app
