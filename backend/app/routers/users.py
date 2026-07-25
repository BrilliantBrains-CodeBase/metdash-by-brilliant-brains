"""User & invitation management.

Authorization rules enforced here (on top of the ``user:*`` permission gates):
  - Escalation guard: an actor may only create/grant/modify a role of strictly
    lower rank than their own, and may never modify a user of equal-or-higher
    rank (``permissions.can_manage_role``).
  - Brand guard: a scoped actor (brand_manager) may only assign brands they
    themselves hold, and may only see/manage users within those brands.

There is no email service yet, so both paths hand back a one-time secret the
admin copies manually: direct create returns a temporary password; an invitation
returns an accept token (the frontend builds the /accept-invite link)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pydantic import BaseModel, Field

from ..auth import audit, passwords, roles, sessions, tokens
from ..auth.audit import AuditAction
from ..auth.dependencies import Principal, current_principal, require
from ..auth.permissions import Permission
from ..db import get_db

router = APIRouter(prefix="/api", tags=["users"])

INVITE_TTL_DAYS = 7


# --------------------------------------------------------------------------- #
# Schemas
# --------------------------------------------------------------------------- #
class UserOut(BaseModel):
    id: str
    email: str
    name: str
    role: str
    brand_ids: list[str] | None
    status: str
    must_change_password: bool
    last_login_at: datetime | None = None
    created_at: datetime | None = None


class UserCreate(BaseModel):
    email: str = Field(min_length=3)
    name: str = Field(min_length=1)
    role: str
    brand_ids: list[str] | None = None


class UserPatch(BaseModel):
    role: str | None = None
    brand_ids: list[str] | None = None
    status: str | None = Field(default=None, pattern="^(active|disabled)$")


class SetPasswordBody(BaseModel):
    password: str | None = Field(default=None, min_length=passwords.MIN_PASSWORD_LENGTH)


class InviteCreate(BaseModel):
    email: str = Field(min_length=3)
    role: str
    brand_ids: list[str] | None = None


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _now() -> datetime:
    return datetime.now(timezone.utc)


def _to_user_out(doc: dict) -> UserOut:
    return UserOut(
        id=str(doc["_id"]),
        email=doc["email"],
        name=doc.get("name", ""),
        role=doc["role"],
        brand_ids=doc.get("brand_ids"),
        status=doc.get("status", "active"),
        must_change_password=bool(doc.get("must_change_password")),
        last_login_at=doc.get("last_login_at"),
        created_at=doc.get("created_at"),
    )


def _validate_role_and_brands(
    actor: Principal, role: str, brand_ids: list[str] | None
) -> list[str] | None:
    """Apply the escalation + brand guards and return the normalized brand_ids
    (None for all-brand roles, a validated list otherwise). Raises 403/400."""
    if not roles.exists(role):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Unknown role")
    if not roles.can_manage_rank(roles.rank(actor.role), roles.rank(role)):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "You cannot grant a role equal to or above your own",
        )
    if roles.sees_all_brands(role):
        # All-brand roles can only be created by all-brand actors.
        if not actor.sees_all_brands():
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "You cannot create an all-brand role",
            )
        return None
    # Scoped role: brand_ids required and must be a subset of the actor's grant.
    ids = [b.strip() for b in (brand_ids or []) if b and b.strip()]
    if not ids:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "This role requires at least one brand"
        )
    if not actor.sees_all_brands():
        allowed = set(actor.brand_ids or [])
        if not set(ids).issubset(allowed):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "You can only assign brands you manage",
            )
    return ids


def _visibility_query(actor: Principal) -> dict:
    """Restrict user/invite listings to what a scoped actor may see."""
    if actor.sees_all_brands():
        return {}
    return {"brand_ids": {"$in": actor.brand_ids or []}}


async def _load_target(db: AsyncIOMotorDatabase, user_id: str) -> dict:
    try:
        oid = ObjectId(user_id)
    except (InvalidId, TypeError) as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found") from exc
    doc = await db.users.find_one({"_id": oid})
    if doc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return doc


def _assert_can_manage_target(actor: Principal, target: dict) -> None:
    if str(target["_id"]) == actor.user_id:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Use the account menu to change your own account"
        )
    if not roles.can_manage_rank(roles.rank(actor.role), roles.rank(target["role"])):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "You cannot manage a user of equal or higher rank",
        )
    if not actor.sees_all_brands():
        target_brands = set(target.get("brand_ids") or [])
        if not target_brands or not target_brands.issubset(set(actor.brand_ids or [])):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "This user is outside your brands")


# --------------------------------------------------------------------------- #
# Users
# --------------------------------------------------------------------------- #
@router.get("/users", dependencies=[Depends(require(Permission.USER_READ))])
async def list_users(
    actor: Principal = Depends(current_principal),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[UserOut]:
    out = []
    async for doc in db.users.find(_visibility_query(actor)).sort("created_at", -1):
        out.append(_to_user_out(doc))
    return out


@router.post("/users", dependencies=[Depends(require(Permission.USER_INVITE))])
async def create_user(
    body: UserCreate,
    actor: Principal = Depends(current_principal),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    """Directly create an active user with a generated temporary password
    (returned once). The user must change it on first login."""
    email = body.email.strip().lower()
    brand_ids = _validate_role_and_brands(actor, body.role, body.brand_ids)
    if await db.users.find_one({"email": email}):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account already exists for this email")

    temp_password = tokens.new_token(12)  # >12 chars, satisfies the policy
    now = _now()
    result = await db.users.insert_one(
        {
            "email": email,
            "name": body.name.strip(),
            "password_hash": passwords.hash_password(temp_password),
            "role": body.role,
            "brand_ids": brand_ids,
            "status": "active",
            "must_change_password": True,
            "last_login_at": None,
            "failed_attempts": 0,
            "locked_until": None,
            "created_at": now,
            "created_by": actor.user_id,
            "updated_at": now,
        }
    )
    await audit.record(
        db, action=AuditAction.USER_UPDATED, actor_user_id=actor.user_id,
        actor_email=actor.email, actor_role=actor.role, target_type="user",
        target_id=str(result.inserted_id), meta={"created": True, "role": body.role},
    )
    doc = await db.users.find_one({"_id": result.inserted_id})
    return {"user": _to_user_out(doc).model_dump(), "temporary_password": temp_password}


@router.patch("/users/{user_id}", dependencies=[Depends(require(Permission.USER_UPDATE))])
async def update_user(
    user_id: str,
    body: UserPatch,
    actor: Principal = Depends(current_principal),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> UserOut:
    target = await _load_target(db, user_id)
    _assert_can_manage_target(actor, target)

    updates: dict = {}
    security_change = False  # role/brand/disable -> revoke the target's sessions
    new_role = body.role if body.role is not None else target["role"]

    if body.role is not None or body.brand_ids is not None:
        brand_ids = _validate_role_and_brands(actor, new_role, body.brand_ids
                                              if body.brand_ids is not None
                                              else target.get("brand_ids"))
        updates["role"] = new_role
        updates["brand_ids"] = brand_ids
        security_change = True
    if body.status is not None:
        updates["status"] = body.status
        if body.status == "disabled":
            security_change = True
    if not updates:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No fields to update")

    updates["updated_at"] = _now()
    await db.users.update_one({"_id": target["_id"]}, {"$set": updates})
    if security_change:
        await sessions.revoke_all_for_user(db, str(target["_id"]))
    await audit.record(
        db, action=AuditAction.USER_UPDATED, actor_user_id=actor.user_id,
        actor_email=actor.email, actor_role=actor.role, target_type="user",
        target_id=str(target["_id"]), meta={"fields": list(updates.keys())},
    )
    doc = await db.users.find_one({"_id": target["_id"]})
    return _to_user_out(doc)


@router.delete("/users/{user_id}", dependencies=[Depends(require(Permission.USER_REMOVE))])
async def remove_user(
    user_id: str,
    actor: Principal = Depends(current_principal),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    target = await _load_target(db, user_id)
    _assert_can_manage_target(actor, target)
    await sessions.revoke_all_for_user(db, str(target["_id"]))
    await db.users.delete_one({"_id": target["_id"]})
    await audit.record(
        db, action=AuditAction.USER_REMOVED, actor_user_id=actor.user_id,
        actor_email=actor.email, actor_role=actor.role, target_type="user",
        target_id=str(target["_id"]), meta={"email": target["email"]},
    )
    return {"status": "removed"}


@router.post(
    "/users/{user_id}/set-password",
    dependencies=[Depends(require(Permission.USER_UPDATE))],
)
async def set_user_password(
    user_id: str,
    body: SetPasswordBody,
    actor: Principal = Depends(current_principal),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    """Admin resets a user's password to a supplied or generated temporary one
    (returned once), forcing a change on next login and revoking sessions."""
    target = await _load_target(db, user_id)
    _assert_can_manage_target(actor, target)
    temp_password = body.password or tokens.new_token(12)
    try:
        pw_hash = passwords.hash_password(temp_password)
    except passwords.WeakPasswordError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    await db.users.update_one(
        {"_id": target["_id"]},
        {"$set": {"password_hash": pw_hash, "must_change_password": True, "updated_at": _now()}},
    )
    await sessions.revoke_all_for_user(db, str(target["_id"]))
    await audit.record(
        db, action=AuditAction.USER_PASSWORD_SET, actor_user_id=actor.user_id,
        actor_email=actor.email, actor_role=actor.role, target_type="user",
        target_id=str(target["_id"]),
    )
    return {"status": "password_set", "temporary_password": temp_password}


# --------------------------------------------------------------------------- #
# Invitations
# --------------------------------------------------------------------------- #
@router.post("/invitations", dependencies=[Depends(require(Permission.USER_INVITE))])
async def create_invitation(
    body: InviteCreate,
    actor: Principal = Depends(current_principal),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    email = body.email.strip().lower()
    brand_ids = _validate_role_and_brands(actor, body.role, body.brand_ids)
    if await db.users.find_one({"email": email}):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account already exists for this email")

    token = tokens.new_token()
    now = _now()
    result = await db.invitations.insert_one(
        {
            "token_hash": tokens.hash_token(token),
            "email": email,
            "role": body.role,
            "brand_ids": brand_ids,
            "expires_at": now + timedelta(days=INVITE_TTL_DAYS),
            "created_by": actor.user_id,
            "created_at": now,
            "accepted_at": None,
            "accepted_user_id": None,
        }
    )
    await audit.record(
        db, action=AuditAction.INVITE_CREATED, actor_user_id=actor.user_id,
        actor_email=actor.email, actor_role=actor.role, target_type="invitation",
        target_id=str(result.inserted_id), meta={"email": email, "role": body.role},
    )
    # Raw token returned exactly once; the UI builds /accept-invite?token=...
    return {
        "id": str(result.inserted_id),
        "email": email,
        "role": body.role,
        "token": token,
        "expires_at": (now + timedelta(days=INVITE_TTL_DAYS)).isoformat(),
    }


@router.get("/invitations", dependencies=[Depends(require(Permission.USER_READ))])
async def list_invitations(
    actor: Principal = Depends(current_principal),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[dict]:
    query = {"accepted_at": None, **_visibility_query(actor)}
    out = []
    async for doc in db.invitations.find(query).sort("created_at", -1):
        out.append(
            {
                "id": str(doc["_id"]),
                "email": doc["email"],
                "role": doc["role"],
                "brand_ids": doc.get("brand_ids"),
                "expires_at": doc.get("expires_at"),
                "created_at": doc.get("created_at"),
            }
        )
    return out


@router.delete("/invitations/{invite_id}", dependencies=[Depends(require(Permission.USER_INVITE))])
async def revoke_invitation(
    invite_id: str,
    actor: Principal = Depends(current_principal),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    try:
        oid = ObjectId(invite_id)
    except (InvalidId, TypeError) as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Invitation not found") from exc
    invite = await db.invitations.find_one({"_id": oid})
    if invite is None or invite.get("accepted_at") is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Invitation not found")
    # Scoped actors can only revoke invites within their brands.
    if not actor.sees_all_brands():
        inv_brands = set(invite.get("brand_ids") or [])
        if not inv_brands.issubset(set(actor.brand_ids or [])):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Outside your brands")
    await db.invitations.delete_one({"_id": oid})
    await audit.record(
        db, action=AuditAction.INVITE_REVOKED, actor_user_id=actor.user_id,
        actor_email=actor.email, actor_role=actor.role, target_type="invitation",
        target_id=invite_id,
    )
    return {"status": "revoked"}
