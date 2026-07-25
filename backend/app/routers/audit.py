"""Audit-log read API. Requires ``audit:read`` (admins + super admins)."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from motor.motor_asyncio import AsyncIOMotorDatabase

from ..auth.dependencies import require
from ..auth.permissions import Permission
from ..db import get_db

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("", dependencies=[Depends(require(Permission.AUDIT_READ))])
async def list_audit(
    brand: str | None = Query(None),
    action: str | None = Query(None),
    actor_user_id: str | None = Query(None),
    since: datetime | None = Query(None),
    limit: int = Query(100, le=500),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[dict]:
    query: dict = {}
    if brand:
        query["brand_id"] = brand
    if action:
        query["action"] = action
    if actor_user_id:
        query["actor_user_id"] = actor_user_id
    if since:
        query["at"] = {"$gte": since}
    out = []
    cursor = db.audit_logs.find(query).sort("at", -1).limit(limit)
    async for doc in cursor:
        doc["_id"] = str(doc["_id"])
        out.append(doc)
    return out
