from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from app.api import account, bio, drafts, health, integrations, jobs, llm, media, meta, overview, pinterest, posts, products, session, threads, tiktok, youtube
from app.api import settings as settings_api
from app.config import get_settings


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


def create_app(*, start_scheduler: bool = True, static_dir: str | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        settings = get_settings()
        from app.auth import get_db
        from app.store.base import INDEXES

        db = (app.dependency_overrides.get(get_db) or get_db)()
        db.ensure_schema(INDEXES)  # tables, then their indexes
        from app.store.firestore_import import import_if_empty

        import_if_empty(db, settings)  # once, at the first start after the move from Firestore
        if start_scheduler and settings.scheduler_enabled:
            from app.scheduler import build_scheduler, load_status, missed_jobs, run_missed
            from app.store import Db
            from app.timeutil import now_utc

            from app.store import categories

            client = get_db()
            categories.seed_shared_if_empty(client)  # Shopee's categories in Portuguese until the first refresh
            uids = load_status(client, settings)
            app.state.scheduler = build_scheduler(client, settings)
            app.state.scheduler.start()
            for uid in uids:
                missed = missed_jobs(Db(client, uid), now_utc())
                if missed:  # a deploy or outage swallowed a daily tick: run it once now
                    app.state.scheduler.add_job(run_missed, args=[missed, client, uid, settings],
                                                id=f"catch_up:{uid}", next_run_time=now_utc())
        yield
        if app.state.scheduler:
            app.state.scheduler.shutdown(wait=True)  # let a running job (e.g. a publish) finish
        jobs.wait_for_runs(timeout=50)  # and one started by hand (the container's grace period is 60 s)

    app = FastAPI(title="Achadinhos Hub", lifespan=lifespan)
    app.state.scheduler = None
    for router in (health, session, account, overview, products, drafts, posts, jobs, settings_api, llm, bio, media, tiktok, meta, threads, youtube, pinterest, integrations):
        app.include_router(router.router, prefix="/api")
    mount_spa(app, Path(static_dir or get_settings().static_dir))
    return app
