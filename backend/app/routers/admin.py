"""Admin/ops endpoints: manually trigger a sync and inspect run history.

Both endpoints are brand-scoped and permission-gated: ``sync:trigger`` to run a
sync, ``sync:read`` to inspect runs. Note the sync itself still uses one Shopify
token from settings (per-brand credentials are a follow-on); the brand scope
here authorizes *who* may trigger it and records the actor."""

from fastapi import APIRouter, BackgroundTasks, Depends, Query

from ..auth import audit
from ..auth.audit import AuditAction
from ..auth.dependencies import BrandContext, Principal, brand_scope, current_principal, require
from ..auth.permissions import Permission
from ..config import Settings, get_settings
from ..db import get_db
from ..sync.runner import run_sync

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.post("/sync", dependencies=[Depends(require(Permission.SYNC_TRIGGER))])
async def trigger_sync(
    background: BackgroundTasks,
    mode: str = Query("daily", pattern="^(daily|backfill)$"),
    wait: bool = Query(False),
    ctx: BrandContext = Depends(brand_scope),
    principal: Principal = Depends(current_principal),
    settings: Settings = Depends(get_settings),
):
    """Trigger a sync. wait=true runs inline and returns the result (handy for
    a first backfill); otherwise it runs in the background."""
    await audit.record(
        get_db(), action=AuditAction.SYNC_TRIGGERED, actor_user_id=principal.user_id,
        actor_email=principal.email, actor_role=principal.role,
        brand_id=ctx.client_id, meta={"mode": mode, "wait": wait},
    )
    if wait:
        detail = await run_sync(get_db(), settings, mode=mode)
        return {"status": "completed", "detail": detail}
    background.add_task(run_sync, get_db(), settings, mode)
    return {"status": "started", "mode": mode}


@router.get("/sync-runs", dependencies=[Depends(require(Permission.SYNC_READ))])
async def sync_runs(
    limit: int = Query(20, le=100),
    ctx: BrandContext = Depends(brand_scope),
):
    runs = []
    cursor = (
        get_db().sync_runs
        .find({"client_id": ctx.client_id})
        .sort("started_at", -1)
        .limit(limit)
    )
    async for r in cursor:
        r["_id"] = str(r["_id"])
        runs.append(r)
    return runs
