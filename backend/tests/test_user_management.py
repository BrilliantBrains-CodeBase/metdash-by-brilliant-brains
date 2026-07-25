"""Escalation guard + invitation lifecycle."""

import pytest

from app.auth.permissions import Role
from .conftest import login, make_brand, make_user


@pytest.fixture
async def seeded(db):
    await make_brand(db, "osn")
    await make_brand(db, "brandb")
    await make_user(db, "admin2@test.local", Role.ADMIN, None)
    await make_user(db, "bm@test.local", Role.BRAND_MANAGER, ["osn"])
    await make_user(db, "super2@test.local", Role.SUPER_ADMIN, None)
    return db


async def test_brand_manager_cannot_create_admin(api, seeded):
    await login(api, "bm@test.local")
    res = await api.post("/api/users", json={
        "email": "x@test.local", "name": "X", "role": "admin",
    })
    assert res.status_code == 403


async def test_brand_manager_cannot_grant_foreign_brand(api, seeded):
    await login(api, "bm@test.local")
    res = await api.post("/api/users", json={
        "email": "v@test.local", "name": "V", "role": "viewer", "brand_ids": ["brandb"],
    })
    assert res.status_code == 403


async def test_brand_manager_creates_scoped_viewer(api, seeded):
    await login(api, "bm@test.local")
    res = await api.post("/api/users", json={
        "email": "v@test.local", "name": "V", "role": "viewer", "brand_ids": ["osn"],
    })
    assert res.status_code == 200, res.text
    assert res.json()["temporary_password"]


async def test_admin_cannot_delete_super_admin(api, seeded, db):
    target = await db.users.find_one({"email": "super2@test.local"})
    await login(api, "admin2@test.local")
    res = await api.request("DELETE", f"/api/users/{target['_id']}")
    assert res.status_code == 403


async def test_invite_accept_and_reuse(api, seeded):
    await login(api, "admin2@test.local")
    res = await api.post("/api/invitations", json={
        "email": "invitee@test.local", "role": "analyst", "brand_ids": ["osn"],
    })
    assert res.status_code == 200, res.text
    token = res.json()["token"]
    await api.post("/api/auth/logout")

    # Accept (anonymous) -> becomes an analyst and is logged in.
    accept = await api.post("/api/auth/accept-invite", json={
        "token": token, "name": "Invitee", "password": "inviteepass12345",
    })
    assert accept.status_code == 200, accept.text
    body = accept.json()
    assert body["role"] == "analyst"
    assert body["brand_ids"] == ["osn"]
    assert "export:create" in body["permissions"]
    await api.post("/api/auth/logout")

    # Token cannot be reused.
    reuse = await api.post("/api/auth/accept-invite", json={
        "token": token, "name": "Again", "password": "inviteepass12345",
    })
    assert reuse.status_code == 400


async def test_password_change_revokes_other_sessions(api, seeded, db):
    # Two independent sessions for the same user (separate cookie jars).
    import httpx
    from app.main import app

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as other:
        await login(api, "bm@test.local")
        await login(other, "bm@test.local")
        assert (await other.get("/api/auth/me")).status_code == 200

        # api changes password -> every session (including `other`) is revoked.
        res = await api.post("/api/auth/change-password", json={
            "current_password": "userpassword12345",
            "new_password": "brandnewpass12345",
        })
        assert res.status_code == 200, res.text
        assert (await other.get("/api/auth/me")).status_code == 401


async def test_login_lockout(api, seeded):
    for _ in range(5):
        r = await api.post("/api/auth/login", json={
            "email": "bm@test.local", "password": "wrongpassword",
        })
        assert r.status_code == 401
    # Even the correct password is refused once locked.
    r = await api.post("/api/auth/login", json={
        "email": "bm@test.local", "password": "userpassword12345",
    })
    assert r.status_code == 401
