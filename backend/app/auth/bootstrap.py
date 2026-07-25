"""First-run bootstrap: seed the super admin and ensure the Phase-1 brand exists.

Runs on startup. If the ``users`` collection is empty and bootstrap credentials
are configured, it creates a ``super_admin`` with ``must_change_password=true``.
Idempotent: does nothing once any user exists.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from motor.motor_asyncio import AsyncIOMotorDatabase

from ..config import Settings
from . import passwords, roles
from .permissions import BUILTIN_ROLE_DEFS, Role

logger = logging.getLogger(__name__)


async def ensure_system_roles(db: AsyncIOMotorDatabase) -> None:
    """Upsert the built-in roles as immutable system roles. Their permission set
    is refreshed from code on every startup so shipping a new built-in
    permission propagates; custom roles are never touched here."""
    for definition in BUILTIN_ROLE_DEFS:
        await db.roles.update_one(
            {"key": definition["key"]},
            {"$set": {
                "name": definition["name"],
                "rank": definition["rank"],
                "permissions": definition["permissions"],
                "all_brands": definition["all_brands"],
                "system": True,
            }},
            upsert=True,
        )


async def ensure_brand(db: AsyncIOMotorDatabase, settings: Settings) -> None:
    """Ensure the configured Phase-1 brand's clients doc exists."""
    await db.clients.update_one(
        {"client_id": settings.client_id},
        {
            "$setOnInsert": {
                "client_id": settings.client_id,
                "name": settings.client_name,
                "timezone": settings.store_timezone,
                "currency": settings.store_currency,
                "sources": ["shopify"],
                "targets": {},
                "status": "active",
                "created_at": datetime.now(timezone.utc),
            }
        },
        upsert=True,
    )


async def ensure_super_admin(db: AsyncIOMotorDatabase, settings: Settings) -> None:
    if await db.users.count_documents({}, limit=1) > 0:
        return
    email = settings.bootstrap_admin_email.strip().lower()
    password = settings.bootstrap_admin_password
    if not email or not password:
        logger.warning(
            "No users exist and BOOTSTRAP_ADMIN_EMAIL/PASSWORD are unset; "
            "no super admin was created. Set them and restart to bootstrap."
        )
        return
    try:
        password_hash = passwords.hash_password(password)
    except passwords.WeakPasswordError as exc:
        logger.error("Bootstrap admin not created: %s", exc)
        return
    now = datetime.now(timezone.utc)
    await db.users.insert_one(
        {
            "email": email,
            "name": "Super Admin",
            "password_hash": password_hash,
            "role": Role.SUPER_ADMIN,
            "brand_ids": None,
            "status": "active",
            "must_change_password": True,
            "last_login_at": None,
            "failed_attempts": 0,
            "locked_until": None,
            "created_at": now,
            "created_by": None,
            "updated_at": now,
        }
    )
    logger.info("Bootstrapped super admin %s (must change password on first login)", email)


async def run(db: AsyncIOMotorDatabase, settings: Settings) -> None:
    await ensure_system_roles(db)
    await roles.reload(db)  # populate the in-memory registry before serving
    await ensure_brand(db, settings)
    await ensure_super_admin(db, settings)
