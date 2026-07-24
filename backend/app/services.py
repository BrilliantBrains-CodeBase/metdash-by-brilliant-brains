"""Read-side aggregations over the daily rollup collections.

All functions take a resolved period and return plain dicts/lists ready for
JSON. Aggregations are cheap `$group`s over pre-computed daily rollups.
"""

from datetime import datetime, timedelta, timezone as dt_timezone
from zoneinfo import ZoneInfo

from . import periods

SOURCE = "shopify"


def _base_match(client_id: str, period: str, tz: str) -> dict:
    return {"client_id": client_id, "source": SOURCE, **periods.date_match(period, tz)}


async def summary(db, client_id: str, period: str, tz: str) -> dict:
    """Headline KPIs: sales/orders from ShopifyQL `daily_metrics`; the
    new-vs-returning split from raw-order `daily_customer_metrics`."""
    match = _base_match(client_id, period, tz)
    # Sales fields — ShopifyQL (authoritative).
    sales = await _first(db.daily_metrics, [
        {"$match": match},
        {"$group": {
            "_id": None,
            "gross_sales": {"$sum": "$gross_sales"},
            "discounts": {"$sum": "$discounts"},
            "returns": {"$sum": "$returns"},
            "net_sales": {"$sum": "$net_sales"},
            "shipping": {"$sum": "$shipping"},
            "return_fees": {"$sum": "$return_fees"},
            "taxes": {"$sum": "$taxes"},
            "total_sales": {"$sum": "$total_sales"},
            "order_count": {"$sum": "$order_count"},
            # Order-weighted AOV so a single-day period returns Shopify's own AOV.
            "aov_weighted": {
                "$sum": {"$multiply": ["$aov", "$order_count"]}
            },
        }},
    ]) or {}
    # Customer split — raw orders (supplementary).
    cust = await _first(db.daily_customer_metrics, [
        {"$match": match},
        {"$group": {
            "_id": None,
            "orders_with_returns": {"$sum": "$orders_with_returns"},
            "new_customers": {"$sum": "$new_customers"},
            "returning_customers": {"$sum": "$returning_customers"},
            "new_customer_orders": {"$sum": "$new_customer_orders"},
            "returning_customer_orders": {"$sum": "$returning_customer_orders"},
            "new_customer_revenue": {"$sum": "$new_customer_revenue"},
            "returning_customer_revenue": {"$sum": "$returning_customer_revenue"},
        }},
    ]) or {}

    doc = {**sales, **cust}
    doc.pop("_id", None)
    orders = doc.get("order_count", 0) or 0
    gross = doc.get("gross_sales", 0.0) or 0.0
    # ShopifyQL's own AOV, order-weighted across the period (matches Shopify
    # exactly for a single day). Return rate from Shopify sales reversals.
    doc["aov"] = (doc.pop("aov_weighted", 0.0) / orders) if orders else 0.0
    cust_orders = (doc.get("new_customer_orders", 0) or 0) + (
        doc.get("returning_customer_orders", 0) or 0)
    ret_orders = doc.get("returning_customer_orders", 0) or 0
    doc["repeat_rate"] = ret_orders / cust_orders if cust_orders else 0.0
    doc["return_rate"] = (doc.get("returns", 0.0) / gross) if gross else 0.0
    return doc


async def sales_breakdown(db, client_id: str, period: str, tz: str) -> dict:
    s = await summary(db, client_id, period, tz)
    return {
        "steps": [
            {"label": "Gross Sales", "value": s.get("gross_sales", 0.0), "kind": "positive"},
            {"label": "Discounts", "value": -s.get("discounts", 0.0), "kind": "negative"},
            {"label": "Sales reversals", "value": -s.get("returns", 0.0), "kind": "negative"},
            {"label": "Net Sales", "value": s.get("net_sales", 0.0), "kind": "subtotal"},
            {"label": "Shipping", "value": s.get("shipping", 0.0), "kind": "positive"},
            {"label": "Return fees", "value": s.get("return_fees", 0.0), "kind": "positive"},
            {"label": "Taxes", "value": s.get("taxes", 0.0), "kind": "positive"},
            {"label": "Total Sales", "value": s.get("total_sales", 0.0), "kind": "total"},
        ]
    }


async def customers(db, client_id: str, period: str, tz: str) -> dict:
    s = await summary(db, client_id, period, tz)
    new_rev = s.get("new_customer_revenue", 0.0)
    ret_rev = s.get("returning_customer_revenue", 0.0)
    new_ord = s.get("new_customer_orders", 0)
    ret_ord = s.get("returning_customer_orders", 0)
    return {
        "revenue_split": [
            {"label": "New", "value": new_rev},
            {"label": "Returning", "value": ret_rev},
        ],
        "order_split": [
            {"label": "New", "value": new_ord},
            {"label": "Returning", "value": ret_ord},
        ],
        "cohort": {
            "new_customers": s.get("new_customers", 0),
            "returning_customers": s.get("returning_customers", 0),
            "repeat_rate": s.get("repeat_rate", 0.0),
        },
    }


def _rollup_to_products(rows: list[dict]) -> list[dict]:
    """Collapse variant-level rows to product level (top widgets & table)."""
    products: dict[str, dict] = {}
    for r in rows:
        key = r.get("product_title") or r["variant_id"]
        p = products.setdefault(key, {
            "variant_id": key, "product_title": r.get("product_title"),
            "variant_title": None, "sku": r.get("sku"),
            "units": 0, "gross_sales": 0.0, "discounts": 0.0,
            "net_sales": 0.0, "orders": 0,
        })
        for f in ("units", "gross_sales", "discounts", "net_sales", "orders"):
            p[f] += r.get(f, 0)
    out = list(products.values())
    out.sort(key=lambda r: r["net_sales"], reverse=True)
    return out


async def products(db, client_id: str, period: str, tz: str, limit: int = 10) -> dict:
    rows = _rollup_to_products(await _product_rows(db, client_id, period, tz))
    top = rows[:limit]
    treemap = [
        {"name": r["product_title"] or r["variant_id"], "value": r["net_sales"]}
        for r in rows[:20]
    ]
    best = rows[:5]
    underperformers = [r for r in rows if r["net_sales"] > 0][-5:][::-1]
    return {
        "top": top,
        "treemap": treemap,
        "best_sellers": best,
        "underperformers": underperformers,
        "total_products": len(rows),
    }


async def products_table(db, client_id: str, period: str, tz: str) -> list[dict]:
    return _rollup_to_products(await _product_rows(db, client_id, period, tz))


async def variants(db, client_id: str, period: str, tz: str, limit: int = 15) -> dict:
    # Variant-level data isn't in ShopifyQL; sourced from raw order records.
    rows = await _product_rows(
        db, client_id, period, tz, collection="daily_variant_metrics"
    )
    rows.sort(key=lambda r: r["net_sales"], reverse=True)
    # "Flavour" aggregation: group by variant_title.
    flavours: dict[str, dict] = {}
    for r in rows:
        key = r.get("variant_title") or "Default"
        f = flavours.setdefault(key, {"name": key, "net_sales": 0.0, "units": 0})
        f["net_sales"] += r["net_sales"]
        f["units"] += r["units"]
    flavour_list = sorted(flavours.values(), key=lambda f: f["net_sales"], reverse=True)
    return {
        "leaderboard": rows[:limit],
        "top_flavours": flavour_list[:12],
        "flavour_share": flavour_list[:8],
    }


async def _product_rows(
    db, client_id: str, period: str, tz: str,
    collection: str = "daily_product_metrics",
) -> list[dict]:
    match = _base_match(client_id, period, tz)
    pipeline = [
        {"$match": match},
        {"$group": {
            "_id": "$variant_id",
            "product_title": {"$first": "$product_title"},
            "variant_title": {"$first": "$variant_title"},
            "sku": {"$first": "$sku"},
            "units": {"$sum": "$units"},
            "gross_sales": {"$sum": "$gross_sales"},
            "discounts": {"$sum": "$discounts"},
            "net_sales": {"$sum": "$net_sales"},
            "orders": {"$sum": "$orders"},
        }},
    ]
    rows = []
    async for d in db[collection].aggregate(pipeline):
        d["variant_id"] = d.pop("_id")
        rows.append(d)
    return rows


async def geo(db, client_id: str, period: str, tz: str, by: str = "state") -> dict:
    match = _base_match(client_id, period, tz)
    group_field = "$state" if by == "state" else "$city"
    pipeline = [
        {"$match": match},
        {"$group": {
            "_id": group_field,
            "net_sales": {"$sum": "$net_sales"},
            "orders": {"$sum": "$orders"},
            "units": {"$sum": "$units"},
            "customers": {"$sum": "$customers"},
        }},
        {"$sort": {"net_sales": -1}},
    ]
    rows = []
    async for d in db.daily_geo_metrics.aggregate(pipeline):
        name = d.pop("_id") or "Unknown"
        d["name"] = name
        rows.append(d)
    return {"by": by, "rows": rows}


async def product_city(db, client_id: str, period: str, tz: str, limit: int = 20) -> list[dict]:
    """Top product x city combinations, computed from raw orders for the period."""
    start, end = _utc_bounds(period, tz)
    match: dict = {"client_id": client_id, "source": SOURCE}
    if start is not None:
        # created_at is stored as a zero-padded UTC ISO string, so lexicographic
        # bounds match chronological order.
        fmt = "%Y-%m-%dT%H:%M:%SZ"
        match["created_at"] = {
            "$gte": start.strftime(fmt),
            "$lte": end.strftime(fmt),
        }
    pipeline = [
        {"$match": match},
        {"$unwind": "$line_items"},
        {"$group": {
            "_id": {
                "product": "$line_items.product_title",
                "city": "$city",
            },
            "net_sales": {"$sum": {"$subtract": [
                "$line_items.gross", "$line_items.discount"]}},
            "units": {"$sum": "$line_items.quantity"},
        }},
        {"$sort": {"net_sales": -1}},
        {"$limit": limit},
    ]
    rows = []
    async for d in db.orders.aggregate(pipeline):
        rows.append({
            "product": d["_id"].get("product") or "Unknown",
            "city": d["_id"].get("city") or "Unknown",
            "net_sales": d["net_sales"],
            "units": d["units"],
        })
    return rows


async def returns(db, client_id: str, period: str, tz: str) -> dict:
    s = await summary(db, client_id, period, tz)
    match = _base_match(client_id, period, tz)
    trend = []
    async for d in db.daily_metrics.find(match).sort("date", 1):
        trend.append({"date": d["date"], "returns": d.get("returns", 0.0)})
    return {
        "returns_value": s.get("returns", 0.0),
        "return_rate": s.get("return_rate", 0.0),
        "orders_with_returns": s.get("orders_with_returns", 0),
        "order_count": s.get("order_count", 0),
        "trend": trend,
    }


async def orders_by_hour(db, client_id: str, period: str, tz: str) -> dict:
    match = _base_match(client_id, period, tz)
    totals = [0] * 24
    async for d in db.daily_metrics.find(match):
        for i, v in enumerate(d.get("orders_by_hour", [])):
            if i < 24:
                totals[i] += v
    peak_hour = max(range(24), key=lambda h: totals[h]) if any(totals) else 0
    return {
        "hours": [{"hour": h, "orders": totals[h]} for h in range(24)],
        "peak_hour": peak_hour,
        "peak_orders": totals[peak_hour],
    }


async def funnel(db, client_id: str, period: str, tz: str) -> dict:
    """Conversion funnel from ShopifyQL sessions. Only `sessions` and the
    Shopify conversion rate are exposed by ShopifyQL, so the intermediate
    stages (added-to-cart, reached-checkout) are reported as unavailable."""
    match = _base_match(client_id, period, tz)
    agg = {"sessions": 0, "added_to_cart": None, "reached_checkout": None,
           "completed_checkout": 0}
    conv_weighted = 0.0
    async for d in db.daily_sessions.find(match):
        f = d.get("funnel", {})
        agg["sessions"] += f.get("sessions") or 0
        agg["completed_checkout"] += f.get("completed_checkout") or 0
        for k in ("added_to_cart", "reached_checkout"):
            v = f.get(k)
            if v is not None:
                agg[k] = (agg[k] or 0) + v
        conv_weighted += (d.get("conversion_rate") or 0) * (f.get("sessions") or 0)
    sessions = agg["sessions"] or 0
    stages = [
        {"label": "Sessions", "value": agg["sessions"]},
        {"label": "Added to cart", "value": agg["added_to_cart"]},
        {"label": "Reached checkout", "value": agg["reached_checkout"]},
        {"label": "Completed checkout", "value": agg["completed_checkout"]},
    ]
    for st in stages:
        v = st["value"]
        st["pct"] = (v / sessions * 100) if (sessions and v is not None) else None
    conv = conv_weighted / sessions if sessions else 0.0
    return {"stages": stages, "conversion_rate": conv, "available": sessions > 0}


async def sessions(db, client_id: str, period: str, tz: str, by: str = "location") -> dict:
    match = _base_match(client_id, period, tz)
    field = {
        "location": "by_location",
        "referrer": "by_referrer_type",
        "landing_page": "by_landing_page",
    }.get(by, "by_location")
    totals: dict[str, float] = {}
    for d in [doc async for doc in db.daily_sessions.find(match)]:
        for item in d.get(field, []):
            name = item.get("name") or item.get("label") or "Unknown"
            totals[name] = totals.get(name, 0) + (item.get("value") or item.get("sessions") or 0)
    rows = sorted(
        ({"name": k, "value": v} for k, v in totals.items()),
        key=lambda r: r["value"], reverse=True,
    )
    return {"by": by, "rows": rows, "available": bool(rows)}


async def latest_insights(db, client_id: str) -> dict:
    doc = await db.insights.find_one(
        {"client_id": client_id}, sort=[("date", -1)]
    )
    if not doc:
        return {"available": False, "bullets": [], "date": None}
    doc.pop("_id", None)
    doc.pop("snapshot", None)
    doc["available"] = True
    return doc


async def last_sync(db, client_id: str, tz: str) -> dict:
    run = await db.sync_runs.find_one(
        {"client_id": client_id, "status": "success"},
        sort=[("finished_at", -1)],
    )
    return {
        "as_of": periods.yesterday(tz).isoformat(),
        "last_success": run["finished_at"].isoformat() if run and run.get("finished_at") else None,
        "last_status": run["status"] if run else "never",
    }


# ---- helpers ----

async def _first(collection, pipeline: list) -> dict | None:
    async for d in collection.aggregate(pipeline):
        return d
    return None


def _utc_bounds(period: str, tz: str) -> tuple[datetime | None, datetime | None]:
    start_d, end_d = periods.resolve(period, tz)
    if start_d is None:
        return None, None
    zone = ZoneInfo(tz)
    start = datetime.fromisoformat(start_d).replace(tzinfo=zone)
    end = (datetime.fromisoformat(end_d).replace(tzinfo=zone)
           + timedelta(days=1) - timedelta(seconds=1))
    return start.astimezone(dt_timezone.utc), end.astimezone(dt_timezone.utc)
