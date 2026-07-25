"""Seed a realistic demo dataset (orders + products + sessions + insights),
recompute rollups, and record a successful sync_run — so the dashboard can be
demoed without a live Shopify connection.

⚠️  DESTRUCTIVE: this DELETES all orders/products/daily_sessions/insights for the
configured CLIENT_ID and replaces them with demo data. Do NOT run it against a
database holding real Shopify data. To create login users without touching any
data, use `seed_users.py` instead.

Usage:  python seed_demo.py         (uses .env / env vars for DB + client)
"""

import asyncio
import random
from datetime import datetime, timedelta, timezone

from app import db as dbmod
from app.config import get_settings
from app.sync import rollups

random.seed(7)

PRODUCTS = [
    ("Jade Toe Strap", ["Blue", "Black", "Tan"], 1600),
    ("Chloe Tan", ["Tan", "Nude"], 1400),
    ("Chloe Black", ["Black"], 1200),
    ("Latina Toe Strap", ["Red", "Brown"], 1100),
    ("Stylus Toe Strap", ["Grey", "White"], 950),
    ("Nova Wrap", ["Olive", "Charcoal"], 1800),
    ("Aria Slide", ["Pink", "Cream"], 1300),
]
GEOS = [
    ("India", "Karnataka", "Bengaluru"),
    ("India", "Maharashtra", "Mumbai"),
    ("India", "Telangana", "Hyderabad"),
    ("India", "Tamil Nadu", "Chennai"),
    ("India", "Delhi", "New Delhi"),
    ("India", "Gujarat", "Ahmedabad"),
]


async def main() -> None:
    settings = get_settings()
    db = await dbmod.connect()
    cid = settings.client_id
    tz = settings.store_timezone

    for coll in ("orders", "products", "daily_sessions", "insights"):
        await db[coll].delete_many({"client_id": cid})

    # Products catalog
    products = []
    for pi, (title, variants, _) in enumerate(PRODUCTS):
        products.append({
            "client_id": cid, "source": "shopify",
            "product_id": f"p{pi}", "title": title, "status": "ACTIVE",
            "variants": [{"variant_id": f"p{pi}-v{vi}", "title": v, "sku": f"{title[:3].upper()}-{vi}"}
                         for vi, v in enumerate(variants)],
        })
    await db.products.insert_many(products)

    # Orders over the last 60 days
    orders = []
    customers: dict[str, bool] = {}
    now = datetime.now(timezone.utc)
    oid = 0
    for day in range(60):
        date = now - timedelta(days=day + 1)
        n = random.randint(20, 60)
        for _ in range(n):
            oid += 1
            country, state, city = random.choice(GEOS)
            cust = f"c{random.randint(1, 400)}"
            returning = cust in customers
            customers[cust] = True
            # 1-3 line items
            items = []
            for _ in range(random.randint(1, 3)):
                pi, (title, variants, base) = random.choice(list(enumerate(PRODUCTS)))
                vi = random.randrange(len(variants))
                qty = random.randint(1, 2)
                unit = base + random.randint(-100, 200)
                gross = unit * qty
                disc = gross * random.choice([0, 0, 0, 0.1, 0.15])
                items.append({
                    "quantity": qty, "gross": float(gross), "discount": round(disc, 2),
                    "variant_id": f"p{pi}-v{vi}", "product_id": f"p{pi}",
                    "product_title": title, "variant_title": variants[vi],
                    "sku": f"{title[:3].upper()}-{vi}",
                })
            order_gross = sum(i["gross"] for i in items)
            order_disc = sum(i["discount"] for i in items)
            refunded = order_gross * 0.9 if random.random() < 0.04 else 0.0
            hour = random.choices(range(24), weights=[1,1,1,1,1,2,3,5,7,8,7,6,6,7,8,9,10,11,10,8,6,4,2,1])[0]
            created = date.replace(hour=hour, minute=random.randint(0, 59))
            orders.append({
                "client_id": cid, "source": "shopify", "order_id": f"o{oid}",
                "name": f"#{1000 + oid}", "created_at": created.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "updated_at": created.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "financial_status": "PAID",
                "discounts": round(order_disc, 2), "refunded": round(refunded, 2),
                "tax": 0.0, "shipping": 0.0, "currency": "INR",
                "customer_id": cust, "customer_order_count": 2 if returning else 1,
                "country": country, "state": state, "city": city,
                "line_items": items,
            })
    await db.orders.insert_many(orders)

    # Sessions (mimics the n8n analytics feed) for the last 60 days
    sessions = []
    for day in range(60):
        d = (now - timedelta(days=day + 1)).date().isoformat()
        s = random.randint(800, 1800)
        atc = int(s * random.uniform(0.05, 0.12))
        rc = int(atc * random.uniform(0.4, 0.7))
        cc = int(rc * random.uniform(0.5, 0.8))
        sessions.append({
            "client_id": cid, "source": "shopify", "date": d,
            "sessions": s,
            "by_location": [{"name": f"{g[2]}", "value": random.randint(50, 400)} for g in GEOS],
            "by_referrer_type": [
                {"name": "social", "value": int(s * 0.55)},
                {"name": "direct", "value": int(s * 0.2)},
                {"name": "search", "value": int(s * 0.12)},
                {"name": "paid", "value": int(s * 0.08)},
                {"name": "unknown", "value": int(s * 0.05)},
            ],
            "by_landing_page": [
                {"name": "/collections/all-day-comfort", "value": int(s * 0.3)},
                {"name": "/collections/best-sellers", "value": int(s * 0.2)},
                {"name": "/", "value": int(s * 0.15)},
                {"name": "/products/jade-toe-strap", "value": int(s * 0.1)},
            ],
            "funnel": {"sessions": s, "added_to_cart": atc,
                       "reached_checkout": rc, "completed_checkout": cc},
        })
    await db.daily_sessions.insert_many(sessions)

    summary = await rollups.recompute_rollups(db, cid, tz)

    # Sample AI insights (real generation needs ANTHROPIC_API_KEY at sync time)
    yesterday = (now - timedelta(days=1)).date().isoformat()
    await db.insights.update_one(
        {"client_id": cid, "date": yesterday, "period": "30d"},
        {"$set": {
            "client_id": cid, "source": "shopify", "date": yesterday, "period": "30d",
            "model": "demo",
            "bullets": [
                {"text": "**Jade Toe Strap** leads net sales this period — concentration risk if it stalls.", "severity": "warning"},
                {"text": "**Bengaluru** and **Mumbai** together drive the majority of revenue.", "severity": "neutral"},
                {"text": "Returns are running low relative to gross sales — healthy fulfillment.", "severity": "positive"},
                {"text": "New vs returning is roughly balanced; repeat rate has room to grow.", "severity": "neutral"},
            ],
        }},
        upsert=True,
    )

    # Record a successful sync so the freshness badge shows a status
    await db.sync_runs.insert_one({
        "client_id": cid, "source": "shopify", "mode": "backfill",
        "status": "success", "started_at": now, "finished_at": now,
        "detail": {"seed": True, "rollups": summary},
    })
    await db.clients.update_one(
        {"client_id": cid},
        {"$setOnInsert": {"client_id": cid, "name": settings.client_name,
                          "timezone": tz, "currency": settings.store_currency,
                          "sources": ["shopify"], "targets": {}, "status": "active",
                          "created_at": now}},
        upsert=True,
    )

    print(f"Seeded: {len(orders)} orders, {len(products)} products, "
          f"{len(sessions)} session-days")
    print("Rollups:", summary)
    print("NOTE: this REPLACES all order/product/session data for "
          f"client '{cid}'. To seed only login users (no data), use "
          "seed_users.py instead.")
    await dbmod.close()


if __name__ == "__main__":
    asyncio.run(main())
