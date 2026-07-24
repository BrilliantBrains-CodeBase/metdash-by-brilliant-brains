"""AI Insights generation via the Claude API.

Runs once at the end of each daily sync: build a compact JSON snapshot from the
day's rollups, ask Claude for structured insight bullets, and store them. Never
raises into the sync pipeline — callers treat failures as best-effort.
"""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from anthropic import AsyncAnthropic
from motor.motor_asyncio import AsyncIOMotorDatabase

from ..config import Settings
from .. import services

logger = logging.getLogger(__name__)

_PROMPT = (Path(__file__).parent / "prompt.md").read_text()


def _parse_bullets(text: str) -> list[dict]:
    """Extract the bullets array from the model's JSON reply, tolerating stray
    prose or markdown code fences."""
    t = text.strip()
    if t.startswith("```"):
        t = t.split("```", 2)[1]
        if t.startswith("json"):
            t = t[4:]
    start, end = t.find("{"), t.rfind("}")
    if start == -1 or end == -1:
        return []
    try:
        return json.loads(t[start : end + 1]).get("bullets", [])
    except json.JSONDecodeError:
        return []


async def _build_snapshot(db, client_id: str, tz: str) -> dict:
    """Compact 30-day rollup snapshot fed to the model."""
    period = "30d"
    summary = await services.summary(db, client_id, period, tz)
    products = await services.products(db, client_id, period, tz)
    geo = await services.geo(db, client_id, period, tz, by="state")
    returns = await services.returns(db, client_id, period, tz)
    funnel = await services.funnel(db, client_id, period, tz)
    return {
        "period": "last 30 days",
        "summary": {
            k: round(v, 2) if isinstance(v, float) else v
            for k, v in summary.items()
        },
        "top_products": [
            {"title": p.get("product_title"), "net_sales": round(p["net_sales"], 2),
             "units": p["units"]}
            for p in products["top"][:8]
        ],
        "underperformers": [
            {"title": p.get("product_title"), "net_sales": round(p["net_sales"], 2)}
            for p in products["underperformers"]
        ],
        "top_states": [
            {"name": r["name"], "net_sales": round(r["net_sales"], 2),
             "orders": r["orders"]}
            for r in geo["rows"][:6]
        ],
        "returns": {
            "value": round(returns["returns_value"], 2),
            "rate": round(returns["return_rate"], 4),
        },
        "funnel": funnel if funnel.get("available") else None,
    }


async def generate_insights(db: AsyncIOMotorDatabase, settings: Settings) -> dict:
    if not settings.anthropic_api_key:
        logger.info("ANTHROPIC_API_KEY not set; skipping insight generation")
        return {"skipped": "no_api_key"}

    tz = settings.store_timezone
    client_id = settings.client_id
    snapshot = await _build_snapshot(db, client_id, tz)

    client = AsyncAnthropic(api_key=settings.anthropic_api_key)
    response = await client.messages.create(
        model=settings.insights_model,
        max_tokens=2000,
        system=_PROMPT,
        messages=[{
            "role": "user",
            "content": (
                "Here is the store's performance snapshot:\n\n"
                + json.dumps(snapshot, indent=2)
            ),
        }],
    )

    text = next((b.text for b in response.content if b.type == "text"), "{}")
    bullets = _parse_bullets(text)

    from ..periods import yesterday
    doc = {
        "client_id": client_id,
        "source": "shopify",
        "date": yesterday(tz).isoformat(),
        "period": "30d",
        "bullets": bullets,
        "snapshot": snapshot,
        "generated_at": datetime.now(timezone.utc),
        "model": settings.insights_model,
    }
    await db.insights.update_one(
        {"client_id": client_id, "date": doc["date"], "period": "30d"},
        {"$set": doc},
        upsert=True,
    )
    logger.info("Generated %d insight bullets", len(bullets))
    return {"bullets": len(bullets)}
