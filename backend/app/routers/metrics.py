"""Read API. All endpoints accept ?period=yesterday|7d|30d|90d|all and are
scoped to the configured Phase-1 client."""

from fastapi import APIRouter, Depends, Query

from .. import services
from ..config import Settings, get_settings
from ..db import get_db

router = APIRouter(prefix="/api", tags=["metrics"])

Period = Query("30d", pattern="^(yesterday|7d|30d|90d|all)$")


def _ctx(settings: Settings = Depends(get_settings)) -> tuple[str, str]:
    return settings.client_id, settings.store_timezone


@router.get("/metrics/summary")
async def get_summary(period: str = Period, ctx=Depends(_ctx)):
    cid, tz = ctx
    return await services.summary(get_db(), cid, period, tz)


@router.get("/metrics/sales-breakdown")
async def get_sales_breakdown(period: str = Period, ctx=Depends(_ctx)):
    cid, tz = ctx
    return await services.sales_breakdown(get_db(), cid, period, tz)


@router.get("/metrics/customers")
async def get_customers(period: str = Period, ctx=Depends(_ctx)):
    cid, tz = ctx
    return await services.customers(get_db(), cid, period, tz)


@router.get("/metrics/products")
async def get_products(period: str = Period, ctx=Depends(_ctx)):
    cid, tz = ctx
    return await services.products(get_db(), cid, period, tz)


@router.get("/metrics/products/table")
async def get_products_table(period: str = Period, ctx=Depends(_ctx)):
    cid, tz = ctx
    return await services.products_table(get_db(), cid, period, tz)


@router.get("/metrics/variants")
async def get_variants(period: str = Period, ctx=Depends(_ctx)):
    cid, tz = ctx
    return await services.variants(get_db(), cid, period, tz)


@router.get("/metrics/geo")
async def get_geo(
    period: str = Period,
    by: str = Query("state", pattern="^(state|city)$"),
    ctx=Depends(_ctx),
):
    cid, tz = ctx
    return await services.geo(get_db(), cid, period, tz, by)


@router.get("/metrics/geo/product-city")
async def get_product_city(period: str = Period, ctx=Depends(_ctx)):
    cid, tz = ctx
    return await services.product_city(get_db(), cid, period, tz)


@router.get("/metrics/returns")
async def get_returns(period: str = Period, ctx=Depends(_ctx)):
    cid, tz = ctx
    return await services.returns(get_db(), cid, period, tz)


@router.get("/metrics/orders-by-hour")
async def get_orders_by_hour(period: str = Period, ctx=Depends(_ctx)):
    cid, tz = ctx
    return await services.orders_by_hour(get_db(), cid, period, tz)


@router.get("/metrics/funnel")
async def get_funnel(period: str = Period, ctx=Depends(_ctx)):
    cid, tz = ctx
    return await services.funnel(get_db(), cid, period, tz)


@router.get("/metrics/sessions")
async def get_sessions(
    period: str = Period,
    by: str = Query("location", pattern="^(location|referrer|landing_page)$"),
    ctx=Depends(_ctx),
):
    cid, tz = ctx
    return await services.sessions(get_db(), cid, period, tz, by)


@router.get("/insights")
async def get_insights(settings: Settings = Depends(get_settings)):
    return await services.latest_insights(get_db(), settings.client_id)


@router.get("/meta/last-sync")
async def get_last_sync(settings: Settings = Depends(get_settings)):
    return await services.last_sync(
        get_db(), settings.client_id, settings.store_timezone
    )


@router.get("/meta/client")
async def get_client(settings: Settings = Depends(get_settings)):
    doc = await get_db().clients.find_one({"client_id": settings.client_id})
    if doc:
        doc.pop("_id", None)
    return doc or {
        "client_id": settings.client_id,
        "name": settings.client_name,
        "currency": settings.store_currency,
    }
