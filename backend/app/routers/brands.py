"""Brand (client) management. ``GET /api/brands`` drives the brand switcher and
returns only the brands the caller may see. Create/update are permission-gated.

Note: creating a brand here registers it for access control and display; wiring
its Shopify credentials + sync is a documented follow-on."""

from __future__ import annotations

import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pydantic import BaseModel, Field

from ..auth import audit
from ..auth.audit import AuditAction
from ..auth.dependencies import Principal, current_principal, require
from ..auth.permissions import Permission
from ..config import Settings, get_settings
from ..db import get_db

router = APIRouter(prefix="/api/brands", tags=["brands"])

_SLUG = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")


class BrandOut(BaseModel):
    client_id: str
    name: str
    currency: str
    timezone: str
    status: str = "active"
    sources: list[str] = []


class BrandCreate(BaseModel):
    client_id: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=1)
    currency: str = "INR"
    timezone: str = "Asia/Kolkata"


class BrandUpdate(BaseModel):
    name: str | None = None
    currency: str | None = None
    timezone: str | None = None
    status: str | None = Field(default=None, pattern="^(active|disabled)$")
    targets: dict | None = None


def _to_out(doc: dict) -> BrandOut:
    return BrandOut(
        client_id=doc["client_id"],
        name=doc.get("name", doc["client_id"]),
        currency=doc.get("currency", "INR"),
        timezone=doc.get("timezone", "Asia/Kolkata"),
        status=doc.get("status", "active"),
        sources=doc.get("sources", []),
    )


@router.get("", dependencies=[Depends(require(Permission.BRAND_READ))])
async def list_brands(
    principal: Principal = Depends(current_principal),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[BrandOut]:
    query: dict = {}
    if not principal.sees_all_brands():
        query = {"client_id": {"$in": principal.brand_ids or []}}
    out = []
    async for doc in db.clients.find(query).sort("name", 1):
        out.append(_to_out(doc))
    return out


@router.post("", dependencies=[Depends(require(Permission.BRAND_CREATE))])
async def create_brand(
    body: BrandCreate,
    principal: Principal = Depends(current_principal),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> BrandOut:
    client_id = body.client_id.strip().lower()
    if not _SLUG.match(client_id):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "client_id must be lowercase letters, digits, '-' or '_' (2-64 chars)",
        )
    if await db.clients.find_one({"client_id": client_id}):
        raise HTTPException(status.HTTP_409_CONFLICT, "A brand with this id already exists")
    doc = {
        "client_id": client_id,
        "name": body.name.strip(),
        "currency": body.currency,
        "timezone": body.timezone,
        "sources": [],
        "targets": {},
        "status": "active",
        "created_at": datetime.now(timezone.utc),
    }
    await db.clients.insert_one(doc)
    await audit.record(
        db, action=AuditAction.BRAND_CREATED, actor_user_id=principal.user_id,
        actor_email=principal.email, actor_role=principal.role,
        target_type="brand", target_id=client_id, brand_id=client_id,
    )
    return _to_out(doc)


@router.patch("/{client_id}", dependencies=[Depends(require(Permission.BRAND_UPDATE))])
async def update_brand(
    client_id: str,
    body: BrandUpdate,
    principal: Principal = Depends(current_principal),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> BrandOut:
    if not principal.can_access_brand(client_id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "No access to this brand")
    updates = {k: v for k, v in body.model_dump(exclude_none=True).items()}
    if not updates:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No fields to update")
    result = await db.clients.find_one_and_update(
        {"client_id": client_id},
        {"$set": {**updates, "updated_at": datetime.now(timezone.utc)}},
        return_document=True,
    )
    if result is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "No access to this brand")
    await audit.record(
        db, action=AuditAction.BRAND_UPDATED, actor_user_id=principal.user_id,
        actor_email=principal.email, actor_role=principal.role,
        target_type="brand", target_id=client_id, brand_id=client_id,
        meta={"fields": list(updates.keys())},
    )
    return _to_out(result)
