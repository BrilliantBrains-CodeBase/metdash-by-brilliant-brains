"""Sync orchestration: fetch from Shopify -> store raw -> recompute rollups
-> generate AI insights. Every run is logged to `sync_runs`, which also drives
the dashboard's "data as of" freshness badge."""

import logging
from datetime import datetime, timedelta, timezone

from motor.motor_asyncio import AsyncIOMotorDatabase

from ..config import Settings
from ..shopify.client import ShopifyClient
from . import rollups, shopifyql

logger = logging.getLogger(__name__)

SOURCE = "shopify"


async def _upsert_orders(db, client_id: str, orders: list[dict]) -> None:
    for o in orders:
        o["client_id"] = client_id
        o["source"] = SOURCE
        await db.orders.update_one(
            {"client_id": client_id, "source": SOURCE, "order_id": o["order_id"]},
            {"$set": o},
            upsert=True,
        )


async def _upsert_products(db, client_id: str, products: list[dict]) -> None:
    for p in products:
        p["client_id"] = client_id
        p["source"] = SOURCE
        await db.products.update_one(
            {"client_id": client_id, "source": SOURCE, "product_id": p["product_id"]},
            {"$set": p},
            upsert=True,
        )


async def _record_start(db, client_id: str, mode: str) -> str:
    run = {
        "client_id": client_id,
        "source": SOURCE,
        "mode": mode,
        "status": "running",
        "started_at": datetime.now(timezone.utc),
        "finished_at": None,
    }
    result = await db.sync_runs.insert_one(run)
    return str(result.inserted_id)


async def _record_finish(db, run_id, status: str, detail: dict) -> None:
    from bson import ObjectId

    await db.sync_runs.update_one(
        {"_id": ObjectId(run_id)},
        {"$set": {
            "status": status,
            "finished_at": datetime.now(timezone.utc),
            "detail": detail,
        }},
    )


async def run_sync(
    db: AsyncIOMotorDatabase,
    settings: Settings,
    mode: str = "daily",
) -> dict:
    """Run a sync. mode='backfill' pulls full history via bulk ops; mode='daily'
    pulls orders updated since the last successful run.

    Rollups are always recomputed in full from stored orders afterward.
    """
    client_id = settings.client_id
    await _ensure_client(db, settings)
    run_id = await _record_start(db, client_id, mode)
    client = ShopifyClient(settings)
    detail: dict = {}
    try:
        if mode == "backfill":
            products = await client.backfill_products()
            await _upsert_products(db, client_id, products)
            orders = await client.backfill_orders()
            await _upsert_orders(db, client_id, orders)
            detail["products_fetched"] = len(products)
            detail["orders_fetched"] = len(orders)
        else:
            since = await _last_success_time(db, client_id)
            orders = await client.orders_updated_since(_iso(since))
            await _upsert_orders(db, client_id, orders)
            # Refresh product catalog daily (cheap, keeps titles/images current).
            products = await client.backfill_products()
            await _upsert_products(db, client_id, products)
            detail["orders_fetched"] = len(orders)
            detail["since"] = _iso(since)

        # Authoritative headline metrics from ShopifyQL.
        if mode == "backfill":
            # Clear ShopifyQL-owned collections so a re-backfill can't leave
            # stale docs from an earlier (raw-order) rollup shape behind.
            for coll in ("daily_metrics", "daily_product_metrics",
                         "daily_geo_metrics", "daily_sessions"):
                await db[coll].delete_many(
                    {"client_id": client_id, "source": "shopify"}
                )
            start = shopifyql.default_backfill_start(
                settings.shopifyql_backfill_days, settings.store_timezone
            )
            end = shopifyql.default_backfill_start(1, settings.store_timezone)
            detail["shopifyql"] = await shopifyql.sync_range(
                db, settings, start, end
            )
        else:
            yday = shopifyql.default_backfill_start(1, settings.store_timezone)
            detail["shopifyql"] = await shopifyql.sync_day(db, settings, yday)

        # Supplementary breakdowns (variant, new/returning) from raw orders.
        detail["rollups"] = await rollups.recompute_rollups(
            db, client_id, settings.store_timezone
        )

        # AI insights: best-effort, never fails the sync.
        try:
            from ..insights.generator import generate_insights
            ins = await generate_insights(db, settings)
            detail["insights"] = ins
        except Exception:  # noqa: BLE001
            logger.exception("Insight generation failed (sync still succeeds)")
            detail["insights_error"] = True

        await _record_finish(db, run_id, "success", detail)
        return detail
    except Exception as exc:  # noqa: BLE001
        logger.exception("Sync failed")
        detail["error"] = str(exc)
        await _record_finish(db, run_id, "failed", detail)
        raise


async def _ensure_client(db, settings: Settings) -> None:
    await db.clients.update_one(
        {"client_id": settings.client_id},
        {"$setOnInsert": {
            "client_id": settings.client_id,
            "name": settings.client_name,
            "shop_domain": settings.shopify_store_domain,
            "timezone": settings.store_timezone,
            "currency": settings.store_currency,
            "sources": ["shopify"],
            "targets": {},  # monthly orders/revenue goals; set later
        }},
        upsert=True,
    )


async def _last_success_time(db, client_id: str) -> datetime:
    run = await db.sync_runs.find_one(
        {"client_id": client_id, "status": "success"},
        sort=[("finished_at", -1)],
    )
    if run and run.get("started_at"):
        # Re-pull from a little before the last run to catch edits at the boundary.
        return run["started_at"] - timedelta(hours=1)
    # No prior success: default to 60 days back.
    return datetime.now(timezone.utc) - timedelta(days=60)


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
