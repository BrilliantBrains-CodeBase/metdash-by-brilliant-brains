"""Authoritative daily rollups sourced from ShopifyQL.

ShopifyQL's `sales`/`sessions` datasets are Shopify's own accounting engine, so
these figures match the client's Shopify Analytics reports and their n8n daily
report (unlike re-aggregating raw orders). This module owns the headline
collections: daily_metrics, daily_product_metrics, daily_geo_metrics,
daily_sessions. See rollups.py for the raw-order supplementary collections.
"""

import logging
from datetime import date as date_cls, datetime, timedelta
from zoneinfo import ZoneInfo

from dateutil import parser as date_parser
from motor.motor_asyncio import AsyncIOMotorDatabase

from ..config import Settings
from ..shopify.client import ShopifyClient

logger = logging.getLogger(__name__)

SOURCE = "shopify"
_MAX_DIM_ROWS = 25  # cap stored session-dimension rows per day


def _f(x) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def _i(x) -> int:
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return 0


def _loc_name(row: dict) -> str:
    city = (row.get("session_city") or "").strip()
    region = (row.get("session_region") or "").strip()
    country = (row.get("session_country") or "").strip()
    parts = [p for p in (city, region) if p and p.lower() != "none"]
    if parts:
        return " · ".join(parts)
    return country or "Unknown"


async def sync_range(
    db: AsyncIOMotorDatabase, settings: Settings, start: str, end: str
) -> dict:
    """Fetch + upsert all ShopifyQL-sourced daily rollups for [start, end]
    (inclusive local dates). Chunks large multi-dimension queries by month."""
    client = ShopifyClient(settings)
    cid = settings.client_id
    tz = ZoneInfo(settings.store_timezone)

    counts = {"metrics": 0, "products": 0, "geo": 0, "sessions": 0}
    for cstart, cend in _month_chunks(start, end):
        counts_c = await _sync_chunk(db, client, cid, tz, cstart, cend)
        for k in counts:
            counts[k] += counts_c[k]
    logger.info("ShopifyQL sync %s..%s -> %s", start, end, counts)
    return counts


async def sync_day(db, settings: Settings, day: str) -> dict:
    return await sync_range(db, settings, day, day)


async def _sync_chunk(db, client: ShopifyClient, cid, tz, start, end) -> dict:
    # 1) Sales by day -> daily_metrics base
    metrics: dict[str, dict] = {}
    for r in await client.run_shopifyql(
        "FROM sales SHOW gross_sales, discounts, returns, net_sales, "
        "shipping_charges, return_fees, taxes, total_sales, orders, "
        f"average_order_value SINCE {start} UNTIL {end} GROUP BY day"
    ):
        d = r.get("day")
        if not d:
            continue
        metrics[d] = {
            "client_id": cid, "source": SOURCE, "date": d,
            "gross_sales": _f(r.get("gross_sales")),
            "discounts": abs(_f(r.get("discounts"))),   # ShopifyQL returns negative
            "returns": abs(_f(r.get("returns"))),
            "net_sales": _f(r.get("net_sales")),
            "shipping": _f(r.get("shipping_charges")),
            "return_fees": _f(r.get("return_fees")),
            "taxes": _f(r.get("taxes")),
            "total_sales": _f(r.get("total_sales")),
            "order_count": _i(r.get("orders")),
            "aov": _f(r.get("average_order_value")),
            "orders_by_hour": [0] * 24,
            "origin": "shopifyql",
        }

    # 2) Orders by day+hour -> orders_by_hour (hour ts is UTC; convert to store tz)
    for r in await client.run_shopifyql(
        f"FROM sales SHOW orders SINCE {start} UNTIL {end} GROUP BY day, hour"
    ):
        hts = r.get("hour")
        if not hts:
            continue
        local = date_parser.isoparse(hts).astimezone(tz)
        day = local.date().isoformat()
        if day in metrics:
            metrics[day]["orders_by_hour"][local.hour] += _i(r.get("orders"))

    await _upsert(db, "daily_metrics", cid, list(metrics.values()),
                  key=("date",))

    # 3) Sales by day+product -> daily_product_metrics (product-level)
    prod_docs = []
    for r in await client.run_shopifyql(
        "FROM sales SHOW gross_sales, net_sales, total_sales, orders "
        f"SINCE {start} UNTIL {end} GROUP BY day, product_title"
    ):
        d = r.get("day")
        title = r.get("product_title") or "Unknown"
        if not d:
            continue
        prod_docs.append({
            "client_id": cid, "source": SOURCE, "date": d,
            "variant_id": title,          # product_title is the group key
            "product_id": None, "product_title": title,
            "variant_title": None, "sku": None,
            "gross_sales": _f(r.get("gross_sales")),
            "discounts": 0.0,
            "net_sales": _f(r.get("net_sales")),
            "units": 0,                   # not exposed by ShopifyQL sales
            "orders": _i(r.get("orders")),
        })
    await _upsert(db, "daily_product_metrics", cid, prod_docs,
                  key=("date", "variant_id"))

    # 4) Sales by day+geo -> daily_geo_metrics
    geo_docs = []
    for r in await client.run_shopifyql(
        "FROM sales SHOW net_sales, orders "
        f"SINCE {start} UNTIL {end} "
        "GROUP BY day, shipping_country, shipping_region, shipping_city"
    ):
        d = r.get("day")
        if not d:
            continue
        geo_docs.append({
            "client_id": cid, "source": SOURCE, "date": d,
            "country": r.get("shipping_country") or None,
            "state": r.get("shipping_region") or None,
            "city": r.get("shipping_city") or None,
            "net_sales": _f(r.get("net_sales")),
            "orders": _i(r.get("orders")),
            "units": 0, "customers": 0,
        })
    await _upsert(db, "daily_geo_metrics", cid, geo_docs,
                  key=("date", "country", "state", "city"))

    # 5) Sessions: totals + conversion_rate, and by dimension
    sessions: dict[str, dict] = {}
    for r in await client.run_shopifyql(
        "FROM sessions SHOW sessions, conversion_rate "
        f"SINCE {start} UNTIL {end} GROUP BY day"
    ):
        d = r.get("day")
        if not d:
            continue
        conv = _f(r.get("conversion_rate"))
        sess = _i(r.get("sessions"))
        sessions[d] = {
            "client_id": cid, "source": SOURCE, "date": d,
            "sessions": sess, "conversion_rate": conv,
            "by_location": [], "by_referrer_type": [], "by_landing_page": [],
            "funnel": {
                "sessions": sess,
                "added_to_cart": None,
                "reached_checkout": None,
                "completed_checkout": round(sess * conv / 100),
            },
        }

    async def _fill_dim(shopifyql: str, field: str, name_fn):
        buckets: dict[str, list] = {}
        for r in await client.run_shopifyql(shopifyql):
            d = r.get("day")
            if not d or d not in sessions:
                continue
            buckets.setdefault(d, []).append(
                {"name": name_fn(r), "value": _i(r.get("sessions"))}
            )
        for d, rows in buckets.items():
            rows.sort(key=lambda x: x["value"], reverse=True)
            sessions[d][field] = rows[:_MAX_DIM_ROWS]

    await _fill_dim(
        "FROM sessions SHOW sessions "
        f"SINCE {start} UNTIL {end} "
        "GROUP BY day, session_country, session_region, session_city",
        "by_location", _loc_name,
    )
    await _fill_dim(
        "FROM sessions SHOW sessions "
        f"SINCE {start} UNTIL {end} GROUP BY day, referrer_source",
        "by_referrer_type",
        lambda r: r.get("referrer_source") or "unknown",
    )
    await _fill_dim(
        "FROM sessions SHOW sessions "
        f"SINCE {start} UNTIL {end} GROUP BY day, landing_page_type, landing_page_path",
        "by_landing_page",
        lambda r: r.get("landing_page_path") or r.get("landing_page_type") or "unknown",
    )
    await _upsert(db, "daily_sessions", cid, list(sessions.values()),
                  key=("date",))

    return {
        "metrics": len(metrics), "products": len(prod_docs),
        "geo": len(geo_docs), "sessions": len(sessions),
    }


async def _upsert(db, collection: str, cid: str, docs: list[dict], key: tuple):
    for doc in docs:
        flt = {"client_id": cid, "source": SOURCE}
        flt.update({k: doc[k] for k in key})
        await db[collection].update_one(flt, {"$set": doc}, upsert=True)


def _month_chunks(start: str, end: str):
    """Yield [chunk_start, chunk_end] month-aligned windows over [start, end]."""
    s = date_cls.fromisoformat(start)
    e = date_cls.fromisoformat(end)
    cur = s
    while cur <= e:
        # last day of cur's month
        if cur.month == 12:
            nxt = date_cls(cur.year + 1, 1, 1)
        else:
            nxt = date_cls(cur.year, cur.month + 1, 1)
        chunk_end = min(e, nxt - timedelta(days=1))
        yield cur.isoformat(), chunk_end.isoformat()
        cur = chunk_end + timedelta(days=1)


def default_backfill_start(days: int, tz_name: str) -> str:
    tz = ZoneInfo(tz_name)
    end = datetime.now(tz).date() - timedelta(days=1)
    return (end - timedelta(days=days - 1)).isoformat()
