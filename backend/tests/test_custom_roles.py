"""Custom roles: creation guards, permission enforcement, live edits, deletion."""

import pytest

from app.auth import roles as role_registry
from app.auth.permissions import Role
from .conftest import login, make_brand, make_user


@pytest.fixture
async def seeded(db):
    await make_brand(db, "osn")
    await make_user(db, "super@test.local", Role.SUPER_ADMIN, None)
    await make_user(db, "admin@test.local", Role.ADMIN, None)
    return db


async def test_only_super_admin_can_manage_roles(api, seeded):
    # Admin has user:read (can list) but not role:manage (cannot create).
    await login(api, "admin@test.local")
    assert (await api.get("/api/roles")).status_code == 200
    assert (await api.get("/api/permissions")).status_code == 403
    res = await api.post("/api/roles", json={
        "key": "growth", "name": "Growth", "rank": 45, "permissions": ["metrics:read"],
    })
    assert res.status_code == 403


async def test_reserved_permissions_rejected(api, seeded):
    await login(api, "super@test.local")
    for reserved in ("role:manage", "impersonate", "platform:manage", "brand:delete"):
        res = await api.post("/api/roles", json={
            "key": "evil", "name": "Evil", "rank": 90,
            "permissions": ["metrics:read", reserved],
        })
        assert res.status_code == 400, reserved


async def test_create_and_enforce_custom_role(api, seeded, db):
    await login(api, "super@test.local")
    # A read-only-plus-export custom role, brand-scoped.
    res = await api.post("/api/roles", json={
        "key": "reporter", "name": "Reporter", "rank": 35,
        "permissions": ["metrics:read", "insights:read", "brand:read", "export:create"],
    })
    assert res.status_code == 200, res.text
    assert res.json()["all_brands"] is False  # forced scoped

    # Assign it to a new user on osn.
    await make_user(db, "rep@test.local", "reporter", ["osn"])
    await api.post("/api/auth/logout")

    await login(api, "rep@test.local")
    me = (await api.get("/api/auth/me")).json()
    assert me["role"] == "reporter"
    assert "export:create" in me["permissions"]
    assert "user:read" not in me["permissions"]
    # Can read metrics for its brand...
    assert (await api.get("/api/metrics/summary?brand=osn&period=30d")).status_code == 200
    # ...but cannot manage users or trigger a sync.
    assert (await api.get("/api/users")).status_code == 403
    assert (await api.post("/api/admin/sync?brand=osn")).status_code == 403


async def test_role_edit_applies_live(api, seeded, db):
    await login(api, "super@test.local")
    await api.post("/api/roles", json={
        "key": "reporter", "name": "Reporter", "rank": 35,
        "permissions": ["metrics:read", "brand:read"],
    })
    await make_user(db, "rep@test.local", "reporter", ["osn"])
    await make_brand(db, "osn")

    # Reporter cannot see sync history yet.
    await api.post("/api/auth/logout")
    await login(api, "rep@test.local")
    assert (await api.get("/api/admin/sync-runs?brand=osn")).status_code == 403

    # Super admin grants sync:read to the role...
    await api.post("/api/auth/logout")
    await login(api, "super@test.local")
    patch = await api.patch("/api/roles/reporter", json={
        "permissions": ["metrics:read", "brand:read", "sync:read"],
    })
    assert patch.status_code == 200

    # ...and the reporter's EXISTING behaviour reflects it on the next request.
    await api.post("/api/auth/logout")
    await login(api, "rep@test.local")
    assert (await api.get("/api/admin/sync-runs?brand=osn")).status_code == 200


async def test_system_roles_immutable(api, seeded):
    await login(api, "super@test.local")
    assert (await api.patch("/api/roles/viewer", json={"name": "X"})).status_code == 403
    assert (await api.request("DELETE", "/api/roles/admin")).status_code == 403


async def test_cannot_delete_role_in_use(api, seeded, db):
    await login(api, "super@test.local")
    await api.post("/api/roles", json={
        "key": "temp", "name": "Temp", "rank": 30, "permissions": ["metrics:read"],
    })
    await make_user(db, "t@test.local", "temp", ["osn"])
    res = await api.request("DELETE", "/api/roles/temp")
    assert res.status_code == 409


async def test_custom_role_rank_must_be_below_actor(api, seeded):
    # rank is capped at 99 by schema; a super_admin (100) may create up to 99.
    await login(api, "super@test.local")
    ok = await api.post("/api/roles", json={
        "key": "high", "name": "High", "rank": 99, "permissions": ["metrics:read"],
    })
    assert ok.status_code == 200
    too_high = await api.post("/api/roles", json={
        "key": "toohigh", "name": "TooHigh", "rank": 150, "permissions": ["metrics:read"],
    })
    assert too_high.status_code == 422  # schema ge/le
