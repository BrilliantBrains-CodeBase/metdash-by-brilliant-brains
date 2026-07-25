"""Server-side sessions backed by the ``sessions`` collection.

The cookie carries an opaque random token; only its SHA-256 is stored, so we can
revoke instantly (delete/flag the doc) without a JWT denylist. Each session has
an absolute expiry (``session_ttl_days``) and a sliding idle expiry
(``session_idle_days``) refreshed on every request via ``touch``.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from motor.motor_asyncio import AsyncIOMotorDatabase

from ..config import Settings
from . import tokens

COOKIE_NAME = "sid"


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def create(
    db: AsyncIOMotorDatabase,
    settings: Settings,
    user_id: str,
    *,
    ip: str | None,
    user_agent: str | None,
    impersonated_by: str | None = None,
) -> str:
    """Create a session and return the raw token to set as the cookie value."""
    token = tokens.new_token()
    now = _now()
    absolute_expiry = now + timedelta(days=settings.session_ttl_days)
    idle_expiry = now + timedelta(days=settings.session_idle_days)
    await db.sessions.insert_one(
        {
            "sid_hash": tokens.hash_token(token),
            "user_id": user_id,
            "created_at": now,
            "last_seen_at": now,
            # Mongo TTL reaps on this field; keep it at the sooner of the two
            # bounds and push it forward on touch (never past the absolute cap).
            "expires_at": min(idle_expiry, absolute_expiry),
            "absolute_expires_at": absolute_expiry,
            "ip": ip,
            "user_agent": user_agent,
            "revoked_at": None,
            "impersonated_by": impersonated_by,
        }
    )
    return token


async def load(db: AsyncIOMotorDatabase, token: str) -> dict | None:
    """Return the live session doc for a cookie token, or None if
    missing/revoked/expired."""
    doc = await db.sessions.find_one({"sid_hash": tokens.hash_token(token)})
    if not doc or doc.get("revoked_at") is not None:
        return None
    expires_at = doc.get("expires_at")
    if expires_at is not None and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at is not None and expires_at <= _now():
        return None
    return doc


async def touch(
    db: AsyncIOMotorDatabase, settings: Settings, session_doc: dict
) -> None:
    """Slide the idle expiry forward, capped at the absolute expiry."""
    now = _now()
    absolute = session_doc.get("absolute_expires_at")
    if absolute is not None and absolute.tzinfo is None:
        absolute = absolute.replace(tzinfo=timezone.utc)
    new_expiry = now + timedelta(days=settings.session_idle_days)
    if absolute is not None:
        new_expiry = min(new_expiry, absolute)
    await db.sessions.update_one(
        {"_id": session_doc["_id"]},
        {"$set": {"last_seen_at": now, "expires_at": new_expiry}},
    )


async def revoke(db: AsyncIOMotorDatabase, token: str) -> None:
    await db.sessions.update_one(
        {"sid_hash": tokens.hash_token(token)},
        {"$set": {"revoked_at": _now()}},
    )


async def revoke_all_for_user(db: AsyncIOMotorDatabase, user_id: str) -> int:
    """Revoke every live session for a user (on password/role/brand change)."""
    result = await db.sessions.update_many(
        {"user_id": user_id, "revoked_at": None},
        {"$set": {"revoked_at": _now()}},
    )
    return result.modified_count
