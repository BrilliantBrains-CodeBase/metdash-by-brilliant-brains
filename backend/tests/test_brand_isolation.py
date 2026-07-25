"""A scoped user must never reach a brand they aren't granted, on any metric
endpoint, and must only see their own brands in the switcher."""

import pytest

from app.auth.permissions import Role
from .conftest import login, make_brand, make_user

# Every read endpoint that resolves through brand_scope.
METRIC_PATHS = [
    "/api/metrics/summary",
    "/api/metrics/sales-breakdown",
    "/api/metrics/customers",
    "/api/metrics/products",
    "/api/metrics/products/table",
    "/api/metrics/variants",
    "/api/metrics/geo",
    "/api/metrics/geo/product-city",
    "/api/metrics/returns",
    "/api/metrics/orders-by-hour",
    "/api/metrics/funnel",
    "/api/metrics/sessions",
    "/api/insights",
    "/api/meta/last-sync",
    "/api/meta/client",
]


@pytest.fixture
async def two_brands(db):
    await make_brand(db, "osn", "One Science")
    await make_brand(db, "brandb", "Brand B")
    await make_user(db, "bm@test.local", Role.BRAND_MANAGER, ["osn"])
    return db


async def test_scoped_user_denied_other_brand(api, two_brands):
    await login(api, "bm@test.local")
    for path in METRIC_PATHS:
        sep = "&" if "?" in path else "?"
        res = await api.get(f"{path}{sep}brand=brandb&period=30d")
        assert res.status_code == 403, f"{path} leaked brandb: {res.status_code}"


async def test_scoped_user_allowed_own_brand(api, two_brands):
    await login(api, "bm@test.local")
    for path in METRIC_PATHS:
        sep = "&" if "?" in path else "?"
        res = await api.get(f"{path}{sep}brand=osn&period=30d")
        assert res.status_code == 200, f"{path} denied own brand: {res.text}"


async def test_brand_list_is_scoped(api, two_brands):
    await login(api, "bm@test.local")
    res = await api.get("/api/brands")
    assert res.status_code == 200
    ids = {b["client_id"] for b in res.json()}
    assert ids == {"osn"}, ids


async def test_default_brand_is_own(api, two_brands):
    # No ?brand= -> scoped user falls back to their first granted brand, not osn
    # by luck. Grant a user only brandb and confirm the default resolves there.
    await make_user(two_brands, "bmb@test.local", Role.BRAND_MANAGER, ["brandb"])
    await login(api, "bmb@test.local")
    res = await api.get("/api/meta/client")
    assert res.status_code == 200
    assert res.json()["client_id"] == "brandb"
