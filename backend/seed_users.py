"""Seed one demo login per role so the RBAC UI can be exercised locally.

Touches ONLY the `users` collection — it never reads or writes any analytics
data, so it is safe to run against a live/real database. Idempotent (existing
emails are left untouched).

Usage:  python seed_users.py         (uses .env / env vars for DB + client)

All demo users share the password `demopassword12345`.
"""

import asyncio
from datetime import datetime, timezone

from app import db as dbmod
from app.auth import passwords
from app.auth.permissions import Role
from app.config import get_settings

PASSWORD = "demopassword12345"


async def main() -> None:
    settings = get_settings()
    db = await dbmod.connect()
    cid = settings.client_id
    now = datetime.now(timezone.utc)

    demo = [
        ("super@demo.local", Role.SUPER_ADMIN, None),
        ("admin@demo.local", Role.ADMIN, None),
        ("manager@demo.local", Role.BRAND_MANAGER, [cid]),
        ("analyst@demo.local", Role.ANALYST, [cid]),
        ("viewer@demo.local", Role.VIEWER, [cid]),
    ]
    pw_hash = passwords.hash_password(PASSWORD)
    created = 0
    for email, role, brand_ids in demo:
        res = await db.users.update_one(
            {"email": email},
            {"$setOnInsert": {
                "email": email, "name": email.split("@")[0].title(),
                "password_hash": pw_hash, "role": role, "brand_ids": brand_ids,
                "status": "active", "must_change_password": False,
                "last_login_at": None, "failed_attempts": 0, "locked_until": None,
                "created_at": now, "created_by": None, "updated_at": now,
            }},
            upsert=True,
        )
        created += 1 if res.upserted_id else 0

    print(f"Demo users ready ({created} created, {len(demo) - created} already existed). "
          f"Password for all: '{PASSWORD}'")
    print("  " + ", ".join(e for e, _, _ in demo))
    await dbmod.close()


if __name__ == "__main__":
    asyncio.run(main())
