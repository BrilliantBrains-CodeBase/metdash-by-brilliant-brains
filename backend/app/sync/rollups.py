"""Supplementary daily rollups from raw orders.

ShopifyQL (shopifyql.py) owns all headline metrics. This module computes only
the breakdowns ShopifyQL cannot provide — variant-level sales and the
new-vs-returning customer split — from stored order records. These figures are
"based on order records" and will differ slightly from Shopify's own accounting;
they are surfaced as supplementary sections, not headline KPIs.
"""

import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from dateutil import parser as date_parser
from motor.motor_asyncio import AsyncIOMotorDatabase

logger = logging.getLogger(__name__)

SOURCE = "shopify"


def _local(dt_iso: str, tz: ZoneInfo) -> datetime:
    return date_parser.isoparse(dt_iso).astimezone(tz)


def _variant_key(li: dict) -> str:
    return li.get("variant_id") or li.get("sku") or li.get("title") or "unknown"


async def recompute_rollups(
    db: AsyncIOMotorDatabase, client_id: str, timezone: str
) -> dict:
    """Rebuild daily_variant_metrics and daily_customer_metrics from stored
    orders."""
    tz = ZoneInfo(timezone)

    orders: list[dict] = []
    async for o in db.orders.find({"client_id": client_id, "source": SOURCE}):
        orders.append(o)

    # First-order date per customer → new vs returning classification.
    first_order: dict[str, datetime] = {}
    for o in orders:
        cid = o.get("customer_id")
        if not cid or not o.get("created_at"):
            continue
        created = _local(o["created_at"], tz)
        if cid not in first_order or created < first_order[cid]:
            first_order[cid] = created

    variant_daily: dict[tuple, dict] = {}
    customer_daily: dict[str, dict] = {}

    for o in orders:
        if not o.get("created_at"):
            continue
        date = _local(o["created_at"], tz).date().isoformat()
        line_items = o.get("line_items") or []
        gross = sum(li.get("gross", 0.0) for li in line_items)
        net = gross - o.get("discounts", 0.0) - o.get("refunded", 0.0)
        cid = o.get("customer_id")
        is_new = bool(
            cid and first_order.get(cid)
            and first_order[cid].date().isoformat() == date
        )

        # Customer split
        c = customer_daily.setdefault(date, _empty_customer(client_id, date))
        c["order_count"] += 1
        if o.get("refunded", 0.0) > 0:
            c["orders_with_returns"] += 1
        if is_new:
            c["new_customer_orders"] += 1
            c["new_customer_revenue"] += net
            c["_new_ids"].add(cid)
        else:
            c["returning_customer_orders"] += 1
            c["returning_customer_revenue"] += net
            if cid:
                c["_returning_ids"].add(cid)

        # Variant split
        for li in line_items:
            key = (date, _variant_key(li))
            v = variant_daily.setdefault(key, _empty_variant(client_id, date, li))
            li_gross = li.get("gross", 0.0)
            li_disc = li.get("discount", 0.0)
            v["units"] += li.get("quantity", 0)
            v["gross_sales"] += li_gross
            v["discounts"] += li_disc
            v["net_sales"] += li_gross - li_disc
            v["_order_ids"].add(o["order_id"])

    variant_docs = [_finalize_variant(v) for v in variant_daily.values()]
    customer_docs = [_finalize_customer(c) for c in customer_daily.values()]

    await _replace(db, "daily_variant_metrics", client_id, variant_docs)
    await _replace(db, "daily_customer_metrics", client_id, customer_docs)

    logger.info(
        "Supplementary rollups: %d variant-days, %d customer-days from %d orders",
        len(variant_docs), len(customer_docs), len(orders),
    )
    return {
        "orders": len(orders),
        "variant_days": len(variant_docs),
        "customer_days": len(customer_docs),
    }


def _empty_variant(client_id: str, date: str, li: dict) -> dict:
    return {
        "client_id": client_id, "source": SOURCE, "date": date,
        "variant_id": _variant_key(li),
        "product_id": li.get("product_id"),
        "product_title": li.get("product_title") or li.get("title"),
        "variant_title": li.get("variant_title") or li.get("variant_name"),
        "sku": li.get("sku"),
        "units": 0, "gross_sales": 0.0, "discounts": 0.0, "net_sales": 0.0,
        "_order_ids": set(),
    }


def _finalize_variant(v: dict) -> dict:
    v["orders"] = len(v.pop("_order_ids"))
    return v


def _empty_customer(client_id: str, date: str) -> dict:
    return {
        "client_id": client_id, "source": SOURCE, "date": date,
        "order_count": 0, "orders_with_returns": 0,
        "new_customer_orders": 0, "returning_customer_orders": 0,
        "new_customer_revenue": 0.0, "returning_customer_revenue": 0.0,
        "_new_ids": set(), "_returning_ids": set(),
    }


def _finalize_customer(c: dict) -> dict:
    c["new_customers"] = len(c.pop("_new_ids"))
    c["returning_customers"] = len(c.pop("_returning_ids"))
    return c


async def _replace(db, collection: str, client_id: str, docs: list[dict]):
    await db[collection].delete_many({"client_id": client_id, "source": SOURCE})
    if docs:
        await db[collection].insert_many(docs)
