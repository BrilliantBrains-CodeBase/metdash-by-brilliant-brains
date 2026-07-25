"""Append-only audit trail writer.

Every auth event, role/brand change, and sync trigger is recorded with actor +
IP. Reads live in ``routers/audit.py``; this module only appends.
"""

from __future__ import annotations

from datetime import datetime, timezone

from motor.motor_asyncio import AsyncIOMotorDatabase


class AuditAction:
    LOGIN = "login"
    LOGIN_FAILED = "login_failed"
    LOGOUT = "logout"
    PASSWORD_CHANGED = "password_changed"
    INVITE_CREATED = "invite_created"
    INVITE_ACCEPTED = "invite_accepted"
    INVITE_REVOKED = "invite_revoked"
    USER_UPDATED = "user_updated"
    USER_REMOVED = "user_removed"
    USER_PASSWORD_SET = "user_password_set"
    BRAND_CREATED = "brand_created"
    BRAND_UPDATED = "brand_updated"
    SYNC_TRIGGERED = "sync_triggered"
    ROLE_CREATED = "role_created"
    ROLE_UPDATED = "role_updated"
    ROLE_DELETED = "role_deleted"


async def record(
    db: AsyncIOMotorDatabase,
    *,
    action: str,
    actor_user_id: str | None,
    actor_email: str | None,
    actor_role: str | None,
    target_type: str | None = None,
    target_id: str | None = None,
    brand_id: str | None = None,
    ip: str | None = None,
    user_agent: str | None = None,
    meta: dict | None = None,
) -> None:
    await db.audit_logs.insert_one(
        {
            "at": datetime.now(timezone.utc),
            "action": action,
            "actor_user_id": actor_user_id,
            "actor_email": actor_email,
            "actor_role": actor_role,
            "target_type": target_type,
            "target_id": target_id,
            "brand_id": brand_id,
            "ip": ip,
            "user_agent": user_agent,
            "meta": meta or {},
        }
    )
