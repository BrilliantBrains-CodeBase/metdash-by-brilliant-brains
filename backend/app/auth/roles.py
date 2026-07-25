"""DB-backed role registry.

Roles (built-in *system* roles + user-defined *custom* roles) live in the
``roles`` collection. This module loads them into an in-memory cache and exposes
sync accessors used on the hot path (``current_principal``, the escalation
guard). The cache is (re)loaded at startup/bootstrap and after every role
mutation via ``reload``.

Single-worker deployment assumption: with one uvicorn worker the cache is always
coherent. Under multiple workers a role edit would need a broadcast/refresh; note
this if the app is ever scaled out.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from motor.motor_asyncio import AsyncIOMotorDatabase


@dataclass(frozen=True)
class RoleDef:
    key: str
    name: str
    rank: int
    permissions: frozenset[str]
    all_brands: bool
    system: bool


@dataclass
class _Registry:
    roles: dict[str, RoleDef] = field(default_factory=dict)


_registry = _Registry()


async def reload(db: AsyncIOMotorDatabase) -> None:
    roles: dict[str, RoleDef] = {}
    async for doc in db.roles.find({}):
        roles[doc["key"]] = RoleDef(
            key=doc["key"],
            name=doc.get("name", doc["key"]),
            rank=int(doc.get("rank", 0)),
            permissions=frozenset(doc.get("permissions", [])),
            all_brands=bool(doc.get("all_brands", False)),
            system=bool(doc.get("system", False)),
        )
    _registry.roles = roles


# --- sync accessors (registry must be loaded first) ----------------------- #
def get(key: str) -> RoleDef | None:
    return _registry.roles.get(key)


def all_roles() -> list[RoleDef]:
    return sorted(_registry.roles.values(), key=lambda r: (-r.rank, r.name))


def exists(key: str) -> bool:
    return key in _registry.roles


def permissions_for(key: str) -> frozenset[str]:
    role = _registry.roles.get(key)
    return role.permissions if role else frozenset()


def rank(key: str) -> int:
    role = _registry.roles.get(key)
    return role.rank if role else 0


def sees_all_brands(key: str) -> bool:
    role = _registry.roles.get(key)
    return bool(role and role.all_brands)


def can_manage_rank(actor_rank: int, target_rank: int) -> bool:
    """An actor may only grant/modify a role of strictly-lower rank."""
    return actor_rank > target_rank
