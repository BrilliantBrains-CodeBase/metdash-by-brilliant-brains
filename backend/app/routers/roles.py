"""Role management: create custom roles and edit their permissions.

Reading roles needs ``user:read`` (so the invite/user forms can populate their
role pickers). Creating/editing/deleting roles needs ``role:manage`` — held only
by the built-in super admin. Built-in *system* roles are immutable here; custom
roles are always brand-scoped (``all_brands`` can never be set) and may only hold
``ASSIGNABLE_PERMISSIONS`` (governance powers are reserved), which together
prevent privilege escalation through a hand-crafted role."""

from __future__ import annotations

import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pydantic import BaseModel, Field

from ..auth import audit, roles
from ..auth.audit import AuditAction
from ..auth.dependencies import Principal, current_principal, require
from ..auth.permissions import (
    ASSIGNABLE_PERMISSIONS,
    PERMISSION_CATALOG,
    Permission,
    RESERVED_PERMISSIONS,
)
from ..db import get_db

router = APIRouter(prefix="/api", tags=["roles"])

_KEY = re.compile(r"^[a-z][a-z0-9_]{1,31}$")


class RoleOut(BaseModel):
    key: str
    name: str
    rank: int
    permissions: list[str]
    all_brands: bool
    system: bool
    user_count: int = 0


class RoleCreate(BaseModel):
    key: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=1)
    rank: int = Field(ge=1, le=99)
    permissions: list[str] = Field(default_factory=list)


class RoleUpdate(BaseModel):
    name: str | None = None
    rank: int | None = Field(default=None, ge=1, le=99)
    permissions: list[str] | None = None


def _validate_permissions(perms: list[str]) -> list[str]:
    cleaned = sorted(set(perms))
    reserved = [p for p in cleaned if p in RESERVED_PERMISSIONS]
    if reserved:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"These permissions cannot be granted to a custom role: {', '.join(reserved)}",
        )
    unknown = [p for p in cleaned if p not in ASSIGNABLE_PERMISSIONS]
    if unknown:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Unknown permissions: {', '.join(unknown)}")
    return cleaned


def _require_rank_below_actor(actor: Principal, rank: int) -> None:
    if not roles.can_manage_rank(roles.rank(actor.role), rank):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "A role's rank must be below your own",
        )


@router.get("/permissions", dependencies=[Depends(require(Permission.ROLE_MANAGE))])
async def list_permissions() -> list[dict]:
    """Assignable-permission catalog for the role editor (reserved powers omitted)."""
    return [p for p in PERMISSION_CATALOG if p["key"] in ASSIGNABLE_PERMISSIONS]


@router.get("/roles", dependencies=[Depends(require(Permission.USER_READ))])
async def list_roles(db: AsyncIOMotorDatabase = Depends(get_db)) -> list[RoleOut]:
    counts: dict[str, int] = {}
    async for row in db.users.aggregate([{"$group": {"_id": "$role", "n": {"$sum": 1}}}]):
        counts[row["_id"]] = row["n"]
    return [
        RoleOut(
            key=r.key, name=r.name, rank=r.rank, permissions=sorted(r.permissions),
            all_brands=r.all_brands, system=r.system, user_count=counts.get(r.key, 0),
        )
        for r in roles.all_roles()
    ]


@router.post("/roles", dependencies=[Depends(require(Permission.ROLE_MANAGE))])
async def create_role(
    body: RoleCreate,
    actor: Principal = Depends(current_principal),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> RoleOut:
    key = body.key.strip().lower()
    if not _KEY.match(key):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "key must be lowercase letters/digits/underscore, starting with a letter",
        )
    if roles.exists(key):
        raise HTTPException(status.HTTP_409_CONFLICT, "A role with this key already exists")
    _require_rank_below_actor(actor, body.rank)
    perms = _validate_permissions(body.permissions)

    now = datetime.now(timezone.utc)
    await db.roles.insert_one({
        "key": key, "name": body.name.strip(), "rank": body.rank,
        "permissions": perms, "all_brands": False, "system": False,
        "created_at": now, "created_by": actor.user_id, "updated_at": now,
    })
    await roles.reload(db)
    await audit.record(
        db, action=AuditAction.ROLE_CREATED, actor_user_id=actor.user_id,
        actor_email=actor.email, actor_role=actor.role, target_type="role",
        target_id=key, meta={"rank": body.rank, "permissions": perms},
    )
    return await _role_out(db, key)


@router.patch("/roles/{key}", dependencies=[Depends(require(Permission.ROLE_MANAGE))])
async def update_role(
    key: str,
    body: RoleUpdate,
    actor: Principal = Depends(current_principal),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> RoleOut:
    role = roles.get(key)
    if role is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Role not found")
    if role.system:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Built-in roles cannot be edited")

    updates: dict = {}
    if body.name is not None:
        updates["name"] = body.name.strip()
    if body.rank is not None:
        _require_rank_below_actor(actor, body.rank)
        updates["rank"] = body.rank
    if body.permissions is not None:
        updates["permissions"] = _validate_permissions(body.permissions)
    if not updates:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No fields to update")

    updates["updated_at"] = datetime.now(timezone.utc)
    await db.roles.update_one({"key": key}, {"$set": updates})
    # Reload so the change is authoritative on the very next request; every
    # Principal is rebuilt from the registry per-request, so live sessions pick
    # up the new permission set immediately (no revoke needed).
    await roles.reload(db)
    await audit.record(
        db, action=AuditAction.ROLE_UPDATED, actor_user_id=actor.user_id,
        actor_email=actor.email, actor_role=actor.role, target_type="role",
        target_id=key, meta={"fields": list(updates.keys())},
    )
    return await _role_out(db, key)


@router.delete("/roles/{key}", dependencies=[Depends(require(Permission.ROLE_MANAGE))])
async def delete_role(
    key: str,
    actor: Principal = Depends(current_principal),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    role = roles.get(key)
    if role is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Role not found")
    if role.system:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Built-in roles cannot be deleted")
    in_use = await db.users.count_documents({"role": key}, limit=1)
    if in_use:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "This role is assigned to one or more users; reassign them first",
        )
    pending = await db.invitations.count_documents({"role": key, "accepted_at": None}, limit=1)
    if pending:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "This role has pending invitations; revoke them first"
        )
    await db.roles.delete_one({"key": key})
    await roles.reload(db)
    await audit.record(
        db, action=AuditAction.ROLE_DELETED, actor_user_id=actor.user_id,
        actor_email=actor.email, actor_role=actor.role, target_type="role", target_id=key,
    )
    return {"status": "deleted"}


async def _role_out(db: AsyncIOMotorDatabase, key: str) -> RoleOut:
    r = roles.get(key)
    n = await db.users.count_documents({"role": key})
    return RoleOut(
        key=r.key, name=r.name, rank=r.rank, permissions=sorted(r.permissions),
        all_brands=r.all_brands, system=r.system, user_count=n,
    )
