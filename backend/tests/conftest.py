"""Test fixtures. Runs the real app against an isolated Mongo database.

We bypass the FastAPI lifespan (which would also start the APScheduler) and
instead connect the db + run bootstrap directly, then drive requests through an
httpx ASGITransport. Each test module gets a freshly-dropped database.
"""

import os
import uuid

# Isolate the test database and provide bootstrap creds *before* app import so
# the cached Settings pick them up.
os.environ["MONGODB_DB"] = f"analytics_dashboard_test_{uuid.uuid4().hex[:8]}"
os.environ["BOOTSTRAP_ADMIN_EMAIL"] = "root@test.local"
os.environ["BOOTSTRAP_ADMIN_PASSWORD"] = "rootpassword12345"
os.environ.setdefault("SHOPIFY_ACCESS_TOKEN", "")  # keep scheduler disabled

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app import db as db_module
from app.auth import bootstrap, passwords
from app.auth.permissions import Role
from app.config import get_settings
from app.main import app

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def db():
    settings = get_settings()
    database = await db_module.connect()
    await bootstrap.run(database, settings)
    try:
        yield database
    finally:
        client = database.client
        await client.drop_database(database.name)
        await db_module.close()


@pytest_asyncio.fixture
async def api(db):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


# --- helpers -------------------------------------------------------------- #
async def make_user(db, email, role, brand_ids, password="userpassword12345"):
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)
    res = await db.users.insert_one(
        {
            "email": email.lower(),
            "name": email.split("@")[0],
            "password_hash": passwords.hash_password(password),
            "role": role,
            "brand_ids": None if role in (Role.SUPER_ADMIN, Role.ADMIN) else brand_ids,
            "status": "active",
            "must_change_password": False,
            "last_login_at": None,
            "failed_attempts": 0,
            "locked_until": None,
            "created_at": now,
            "created_by": None,
            "updated_at": now,
        }
    )
    return str(res.inserted_id)


async def make_brand(db, client_id, name=None):
    from datetime import datetime, timezone

    await db.clients.update_one(
        {"client_id": client_id},
        {"$setOnInsert": {
            "client_id": client_id, "name": name or client_id,
            "timezone": "Asia/Kolkata", "currency": "INR",
            "sources": ["shopify"], "targets": {}, "status": "active",
            "created_at": datetime.now(timezone.utc),
        }},
        upsert=True,
    )


async def login(api, email, password="userpassword12345"):
    """Log in and return a client-cookie-carrying api (httpx persists cookies)."""
    res = await api.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res
