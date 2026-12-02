from fastapi import APIRouter, Request

router = APIRouter()


@router.get("/health")
def health(request: Request):
    # No database check: probes run often, and each Firestore read counts against the free quota.
    scheduler = getattr(request.app.state, "scheduler", None)
    return {"status": "ok", "scheduler": bool(scheduler and scheduler.running)}
