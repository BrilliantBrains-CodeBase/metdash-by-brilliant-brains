"""Read API. All endpoints accept ?period=yesterday|7d|30d|90d|all and
?brand=<client_id> (defaults to the caller's brand). Every route requires
``metrics:read`` (or ``insights:read``) and resolves its brand through
``brand_scope``, which authorizes access and supplies the brand's timezone."""

from fastapi import APIRouter, Depends, Query

from .. import services
from ..auth.dependencies import BrandContext, brand_scope, require
from ..auth.permissions import Permission
from ..db import get_db

router = APIRouter(prefix="/api", tags=["metrics"])

Period = Query("30d", pattern="^(yesterday|7d|30d|90d|all)$")

# Applied to every data route: authorize the permission, then resolve+authorize
# the brand. brand_scope already requires brand:read; metrics:read is the gate
# for the numbers themselves.
_read = [Depends(require(Permission.METRICS_READ))]
_insights = [Depends(require(Permission.INSIGHTS_READ))]


@router.get("/metrics/summary", dependencies=_read)
async def get_summary(period: str = Period, ctx: BrandContext = Depends(brand_scope)):
    return await services.summary(get_db(), ctx.client_id, period, ctx.timezone)


@router.get("/metrics/sales-breakdown", dependencies=_read)
async def get_sales_breakdown(period: str = Period, ctx: BrandContext = Depends(brand_scope)):
    return await services.sales_breakdown(get_db(), ctx.client_id, period, ctx.timezone)


@router.get("/metrics/customers", dependencies=_read)
async def get_customers(period: str = Period, ctx: BrandContext = Depends(brand_scope)):
    return await services.customers(get_db(), ctx.client_id, period, ctx.timezone)


@router.get("/metrics/products", dependencies=_read)
async def get_products(period: str = Period, ctx: BrandContext = Depends(brand_scope)):
    return await services.products(get_db(), ctx.client_id, period, ctx.timezone)


@router.get("/metrics/products/table", dependencies=_read)
async def get_products_table(period: str = Period, ctx: BrandContext = Depends(brand_scope)):
    return await services.products_table(get_db(), ctx.client_id, period, ctx.timezone)


@router.get("/metrics/variants", dependencies=_read)
async def get_variants(period: str = Period, ctx: BrandContext = Depends(brand_scope)):
    return await services.variants(get_db(), ctx.client_id, period, ctx.timezone)


@router.get("/metrics/geo", dependencies=_read)
async def get_geo(
    period: str = Period,
    by: str = Query("state", pattern="^(state|city)$"),
    ctx: BrandContext = Depends(brand_scope),
):
    return await services.geo(get_db(), ctx.client_id, period, ctx.timezone, by)


@router.get("/metrics/geo/product-city", dependencies=_read)
async def get_product_city(period: str = Period, ctx: BrandContext = Depends(brand_scope)):
    return await services.product_city(get_db(), ctx.client_id, period, ctx.timezone)


@router.get("/metrics/returns", dependencies=_read)
async def get_returns(period: str = Period, ctx: BrandContext = Depends(brand_scope)):
    return await services.returns(get_db(), ctx.client_id, period, ctx.timezone)


@router.get("/metrics/orders-by-hour", dependencies=_read)
async def get_orders_by_hour(period: str = Period, ctx: BrandContext = Depends(brand_scope)):
    return await services.orders_by_hour(get_db(), ctx.client_id, period, ctx.timezone)


@router.get("/metrics/funnel", dependencies=_read)
async def get_funnel(period: str = Period, ctx: BrandContext = Depends(brand_scope)):
    return await services.funnel(get_db(), ctx.client_id, period, ctx.timezone)


@router.get("/metrics/sessions", dependencies=_read)
async def get_sessions(
    period: str = Period,
    by: str = Query("location", pattern="^(location|referrer|landing_page)$"),
    ctx: BrandContext = Depends(brand_scope),
):
    return await services.sessions(get_db(), ctx.client_id, period, ctx.timezone, by)


@router.get("/insights", dependencies=_insights)
async def get_insights(ctx: BrandContext = Depends(brand_scope)):
    return await services.latest_insights(get_db(), ctx.client_id)


@router.get("/meta/last-sync", dependencies=_read)
async def get_last_sync(ctx: BrandContext = Depends(brand_scope)):
    return await services.last_sync(get_db(), ctx.client_id, ctx.timezone)


@router.get("/meta/client", dependencies=_read)
async def get_client(ctx: BrandContext = Depends(brand_scope)):
    doc = await get_db().clients.find_one({"client_id": ctx.client_id})
    if doc:
        doc.pop("_id", None)
    return doc or {
        "client_id": ctx.client_id,
        "name": ctx.name,
        "currency": ctx.currency,
    }
