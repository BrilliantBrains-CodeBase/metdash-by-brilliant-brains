"""FastAPI dependencies: the authorization choke point.

Three layers, composed per route:
  - ``current_principal`` : cookie -> session -> user; 401 if absent/expired/disabled.
  - ``require(*perms)``   : 403 unless the principal holds every listed permission.
  - ``brand_scope``       : resolves ?brand=, asserts the principal may see it,
                            loads the clients doc -> BrandContext. Direct
                            replacement for the old ``_ctx``.

Deny-by-default: a metrics/admin route without ``require(...)`` is a bug, and
``tests/test_route_coverage.py`` enforces that.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from bson import ObjectId
from fastapi import Depends, HTTPException, Query, Request, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from ..config import Settings, get_settings
from ..db import get_db
from . import permissions, roles, sessions


@dataclass
class Principal:
    user_id: str
    email: str
    name: str
    role: str
    # None => all brands (super_admin / admin). Otherwise the allowed brand ids.
    brand_ids: list[str] | None
    perms: frozenset[str] = field(default_factory=frozenset)
    session_token: str | None = None
    impersonated_by: str | None = None

    def has(self, permission: str) -> bool:
        return permission in self.perms

    def sees_all_brands(self) -> bool:
        return self.brand_ids is None

    def can_access_brand(self, brand_id: str) -> bool:
        return self.sees_all_brands() or brand_id in (self.brand_ids or [])


@dataclass
class BrandContext:
    client_id: str
    timezone: str
    currency: str
    name: str


def client_ip(request: Request) -> str | None:
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else None


async def current_principal(
    request: Request,
    db: AsyncIOMotorDatabase = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Principal:
    token = request.cookies.get(sessions.COOKIE_NAME)
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")

    session_doc = await sessions.load(db, token)
    if session_doc is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired")

    user = await db.users.find_one({"_id": ObjectId(session_doc["user_id"])})
    if user is None or user.get("status") == "disabled":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account unavailable")

    await sessions.touch(db, settings, session_doc)

    # Permissions + brand scope come from the role registry, so a role whose
    # permissions were just edited (or deleted) takes effect on the next request.
    role = user["role"]
    all_brands = roles.sees_all_brands(role)
    return Principal(
        user_id=str(user["_id"]),
        email=user["email"],
        name=user.get("name", ""),
        role=role,
        brand_ids=None if all_brands else user.get("brand_ids", []),
        perms=roles.permissions_for(role),
        session_token=token,
        impersonated_by=session_doc.get("impersonated_by"),
    )


def require(*needed: str):
    """Dependency factory: 403 unless the principal holds all ``needed`` perms."""

    async def _dep(principal: Principal = Depends(current_principal)) -> Principal:
        for perm in needed:
            if not principal.has(perm):
                raise HTTPException(
                    status.HTTP_403_FORBIDDEN,
                    "You do not have permission to perform this action",
                )
        return principal

    return _dep


async def brand_scope(
    principal: Principal = Depends(current_principal),
    db: AsyncIOMotorDatabase = Depends(get_db),
    brand: str | None = Query(
        None, description="Brand (client) id; defaults to the caller's brand"
    ),
) -> BrandContext:
    """Resolve and authorize the target brand, then load its clients doc.

    Requires ``brand:read``. Scoped users must pass or default to a brand they
    are granted; unknown/forbidden brands 403 (never 404, to avoid leaking which
    brands exist)."""
    if not principal.has(permissions.Permission.BRAND_READ):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "No brand access")

    brand_id = brand
    if brand_id is None:
        if principal.sees_all_brands():
            # Fall back to the single configured Phase-1 brand for all-brand roles.
            brand_id = get_settings().client_id
        elif principal.brand_ids:
            brand_id = principal.brand_ids[0]
        else:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "No brand assigned")

    if not principal.can_access_brand(brand_id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "No access to this brand")

    doc = await db.clients.find_one({"client_id": brand_id})
    if doc is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "No access to this brand")

    settings = get_settings()
    return BrandContext(
        client_id=brand_id,
        timezone=doc.get("timezone") or settings.store_timezone,
        currency=doc.get("currency") or settings.store_currency,
        name=doc.get("name") or brand_id,
    )
