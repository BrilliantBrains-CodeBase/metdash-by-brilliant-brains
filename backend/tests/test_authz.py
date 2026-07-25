"""Permission-matrix regression net: for each (role x endpoint) assert the
expected 200/403 (or 401 when unauthenticated). This is the single most
important guard for the whole RBAC feature."""

import pytest

import app.routers.admin as admin_router
from app.auth.permissions import Role
from .conftest import login, make_brand, make_user

BRAND = "osn"  # bootstrap already ensures this brand exists


@pytest.fixture(autouse=True)
def no_real_sync(monkeypatch):
    """The matrix asserts authorization, not sync execution — stub run_sync so a
    permitted trigger doesn't reach out to the real Shopify store."""
    async def _fake(*args, **kwargs):
        return {"ok": True}

    monkeypatch.setattr(admin_router, "run_sync", _fake)


@pytest.fixture
async def seeded(db):
    await make_brand(db, BRAND)
    await make_user(db, "admin2@test.local", Role.ADMIN, None)
    await make_user(db, "bm@test.local", Role.BRAND_MANAGER, [BRAND])
    await make_user(db, "analyst@test.local", Role.ANALYST, [BRAND])
    await make_user(db, "viewer@test.local", Role.VIEWER, [BRAND])
    return db


# endpoint -> {role: expected_status}
CASES = {
    ("GET", "/api/metrics/summary?period=30d"): {
        "viewer@test.local": 200, "analyst@test.local": 200,
        "bm@test.local": 200, "admin2@test.local": 200,
    },
    ("POST", "/api/admin/sync?mode=daily"): {
        "viewer@test.local": 403, "analyst@test.local": 200,
        "bm@test.local": 200, "admin2@test.local": 200,
    },
    ("GET", "/api/admin/sync-runs"): {
        "viewer@test.local": 403, "analyst@test.local": 200,
        "bm@test.local": 200, "admin2@test.local": 200,
    },
    ("GET", "/api/users"): {
        "viewer@test.local": 403, "analyst@test.local": 403,
        "bm@test.local": 200, "admin2@test.local": 200,
    },
    ("GET", "/api/audit"): {
        "viewer@test.local": 403, "analyst@test.local": 403,
        "bm@test.local": 403, "admin2@test.local": 200,
    },
    ("POST", "/api/brands"): {
        # body-less POST -> validation happens after auth; we only assert the
        # auth verdict, so allow 422 for those permitted past the gate.
        "viewer@test.local": 403, "analyst@test.local": 403,
        "bm@test.local": 403, "admin2@test.local": 422,
    },
}


async def _call(api, method, path):
    if method == "GET":
        return await api.get(path)
    return await api.request(method, path)


@pytest.mark.parametrize("method,path", list(CASES.keys()))
async def test_matrix(api, seeded, method, path):
    expected = CASES[(method, path)]
    for email, want in expected.items():
        await login(api, email)
        res = await _call(api, method, path)
        assert res.status_code == want, (
            f"{email} {method} {path} -> {res.status_code}, wanted {want}: {res.text}"
        )
        await api.post("/api/auth/logout")


async def test_unauthenticated_is_401(api, seeded):
    # No cookie at all -> 401 on every protected endpoint.
    for method, path in CASES:
        res = await _call(api, method, path)
        assert res.status_code == 401, f"{method} {path} -> {res.status_code}"


async def test_disabled_user_session_dies(api, db, seeded):
    await login(api, "viewer@test.local")
    assert (await api.get("/api/metrics/summary?period=30d")).status_code == 200
    await db.users.update_one(
        {"email": "viewer@test.local"}, {"$set": {"status": "disabled"}}
    )
    # Existing session must now fail closed.
    assert (await api.get("/api/metrics/summary?period=30d")).status_code == 401
