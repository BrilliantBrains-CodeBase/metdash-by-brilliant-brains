"""MongoDB connection (motor) and index setup.

Every analytics document carries `client_id` and `source` so multi-client /
multi-source becomes a query filter later rather than a migration.
"""

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from .config import get_settings

_client: AsyncIOMotorClient | None = None
_db: AsyncIOMotorDatabase | None = None


def get_db() -> AsyncIOMotorDatabase:
    if _db is None:
        raise RuntimeError("Database not initialized. Call connect() first.")
    return _db


async def connect() -> AsyncIOMotorDatabase:
    global _client, _db
    settings = get_settings()
    _client = AsyncIOMotorClient(settings.mongodb_uri, tz_aware=True)
    _db = _client[settings.mongodb_db]
    await _ensure_indexes(_db)
    return _db


async def close() -> None:
    global _client, _db
    if _client is not None:
        _client.close()
    _client = None
    _db = None


async def _ensure_indexes(db: AsyncIOMotorDatabase) -> None:
    await db.clients.create_index("client_id", unique=True)

    await db.orders.create_index(
        [("client_id", 1), ("source", 1), ("order_id", 1)], unique=True
    )
    await db.orders.create_index([("client_id", 1), ("created_at", 1)])
    await db.orders.create_index([("client_id", 1), ("updated_at", 1)])

    await db.products.create_index(
        [("client_id", 1), ("source", 1), ("product_id", 1)], unique=True
    )

    await db.daily_metrics.create_index(
        [("client_id", 1), ("source", 1), ("date", 1)], unique=True
    )
    await db.daily_metrics.create_index([("client_id", 1), ("date", 1)])

    await db.daily_product_metrics.create_index(
        [("client_id", 1), ("source", 1), ("date", 1), ("variant_id", 1)],
        unique=True,
    )
    await db.daily_product_metrics.create_index([("client_id", 1), ("date", 1)])

    await db.daily_variant_metrics.create_index(
        [("client_id", 1), ("source", 1), ("date", 1), ("variant_id", 1)],
        unique=True,
    )
    await db.daily_variant_metrics.create_index([("client_id", 1), ("date", 1)])

    await db.daily_customer_metrics.create_index(
        [("client_id", 1), ("source", 1), ("date", 1)], unique=True
    )
    await db.daily_customer_metrics.create_index([("client_id", 1), ("date", 1)])

    await db.daily_geo_metrics.create_index(
        [("client_id", 1), ("source", 1), ("date", 1),
         ("country", 1), ("state", 1), ("city", 1)],
        unique=True,
    )
    await db.daily_geo_metrics.create_index([("client_id", 1), ("date", 1)])

    await db.daily_sessions.create_index(
        [("client_id", 1), ("source", 1), ("date", 1)], unique=True
    )
    await db.daily_sessions.create_index([("client_id", 1), ("date", 1)])

    await db.insights.create_index(
        [("client_id", 1), ("date", 1), ("period", 1)], unique=True
    )

    await db.sync_runs.create_index([("client_id", 1), ("started_at", -1)])

    # --- Auth / RBAC collections ---
    await db.roles.create_index("key", unique=True)

    await db.users.create_index("email", unique=True)
    await db.users.create_index("role")

    await db.sessions.create_index("sid_hash", unique=True)
    await db.sessions.create_index("user_id")
    # TTL: Mongo reaps sessions once expires_at passes.
    await db.sessions.create_index("expires_at", expireAfterSeconds=0)

    await db.invitations.create_index("token_hash", unique=True)
    await db.invitations.create_index("email")
    await db.invitations.create_index("expires_at", expireAfterSeconds=0)

    await db.audit_logs.create_index([("at", -1)])
    await db.audit_logs.create_index([("brand_id", 1), ("at", -1)])
    await db.audit_logs.create_index([("actor_user_id", 1), ("at", -1)])
