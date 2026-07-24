"""Admin/ops endpoints: manually trigger a sync and inspect run history.

Phase 1 has no auth; these are intended for local/ops use behind the VPS.
"""

from fastapi import APIRouter, BackgroundTasks, Depends, Query

from ..config import Settings, get_settings
from ..db import get_db
from ..sync.runner import run_sync

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.post("/sync")
async def trigger_sync(
    background: BackgroundTasks,
    mode: str = Query("daily", pattern="^(daily|backfill)$"),
    wait: bool = Query(False),
    settings: Settings = Depends(get_settings),
):
    """Trigger a sync. wait=true runs inline and returns the result (handy for
    a first backfill); otherwise it runs in the background."""
    if wait:
        detail = await run_sync(get_db(), settings, mode=mode)
        return {"status": "completed", "detail": detail}
    background.add_task(run_sync, get_db(), settings, mode)
    return {"status": "started", "mode": mode}


@router.get("/sync-runs")
async def sync_runs(
    limit: int = Query(20, le=100),
    settings: Settings = Depends(get_settings),
):
    runs = []
    cursor = (
        get_db().sync_runs
        .find({"client_id": settings.client_id})
        .sort("started_at", -1)
        .limit(limit)
    )
    async for r in cursor:
        r["_id"] = str(r["_id"])
        runs.append(r)
    return runs
