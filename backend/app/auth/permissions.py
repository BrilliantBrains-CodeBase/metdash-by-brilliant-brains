"""Roles, permissions, and the role->permission matrix.

This module is the single source of truth for authorization. Routers reference
``Permission`` constants via ``dependencies.require(...)``; the frontend mirrors
``ROLE_PERMISSIONS`` for UI affordances only (the backend stays authoritative).

Scoping note: a role either sees *all* brands or only its assigned ``brand_ids``.
That distinction is enforced in ``dependencies.brand_scope`` using
``sees_all_brands(role)`` — the permission set itself is brand-agnostic (a
``brand_manager`` holds ``metrics:read`` the same as an ``admin`` does; the
difference is which brands ``brand_scope`` will let them resolve).
"""

from __future__ import annotations


class Role:
    SUPER_ADMIN = "super_admin"
    ADMIN = "admin"
    BRAND_MANAGER = "brand_manager"
    ANALYST = "analyst"
    VIEWER = "viewer"


ALL_ROLES = (
    Role.SUPER_ADMIN,
    Role.ADMIN,
    Role.BRAND_MANAGER,
    Role.ANALYST,
    Role.VIEWER,
)

# Higher rank = more powerful. Used for the escalation guard: you may never
# grant a role with rank >= your own, nor modify a user whose rank >= your own.
ROLE_RANK: dict[str, int] = {
    Role.SUPER_ADMIN: 100,
    Role.ADMIN: 80,
    Role.BRAND_MANAGER: 60,
    Role.ANALYST: 40,
    Role.VIEWER: 20,
}

# Roles whose brand_ids is null (they see every brand). Everyone else is scoped
# to their assigned brand_ids.
_ALL_BRAND_ROLES = frozenset({Role.SUPER_ADMIN, Role.ADMIN})


class Permission:
    METRICS_READ = "metrics:read"
    INSIGHTS_READ = "insights:read"
    BRAND_READ = "brand:read"
    EXPORT_CREATE = "export:create"
    SYNC_TRIGGER = "sync:trigger"
    SYNC_READ = "sync:read"
    BRAND_UPDATE = "brand:update"
    BRAND_CREATE = "brand:create"
    BRAND_DELETE = "brand:delete"
    INTEGRATION_MANAGE = "integration:manage"
    USER_READ = "user:read"
    USER_INVITE = "user:invite"
    USER_UPDATE = "user:update"
    USER_REMOVE = "user:remove"
    AUDIT_READ = "audit:read"
    ROLE_MANAGE = "role:manage"
    PLATFORM_MANAGE = "platform:manage"
    IMPERSONATE = "impersonate"


P = Permission

# Human labels + grouping for the role editor UI (served via /api/permissions).
PERMISSION_CATALOG: list[dict[str, str]] = [
    {"key": P.METRICS_READ, "label": "View metrics", "group": "Analytics"},
    {"key": P.INSIGHTS_READ, "label": "View AI insights", "group": "Analytics"},
    {"key": P.EXPORT_CREATE, "label": "Export data", "group": "Analytics"},
    {"key": P.BRAND_READ, "label": "View brands", "group": "Brands"},
    {"key": P.BRAND_UPDATE, "label": "Edit brand settings & targets", "group": "Brands"},
    {"key": P.BRAND_CREATE, "label": "Create brands", "group": "Brands"},
    {"key": P.INTEGRATION_MANAGE, "label": "Manage integrations", "group": "Brands"},
    {"key": P.SYNC_TRIGGER, "label": "Trigger a data sync", "group": "Operations"},
    {"key": P.SYNC_READ, "label": "View sync history", "group": "Operations"},
    {"key": P.USER_READ, "label": "View users", "group": "Team"},
    {"key": P.USER_INVITE, "label": "Invite / create users", "group": "Team"},
    {"key": P.USER_UPDATE, "label": "Edit users", "group": "Team"},
    {"key": P.USER_REMOVE, "label": "Remove users", "group": "Team"},
    {"key": P.AUDIT_READ, "label": "View audit log", "group": "Team"},
]

# Governance powers reserved for the built-in super admin. Custom roles may NOT
# hold these, which prevents privilege escalation via a hand-crafted role.
RESERVED_PERMISSIONS: frozenset[str] = frozenset(
    {P.ROLE_MANAGE, P.PLATFORM_MANAGE, P.IMPERSONATE, P.BRAND_DELETE}
)

# Permissions that a custom role is allowed to hold.
ASSIGNABLE_PERMISSIONS: frozenset[str] = frozenset(
    p["key"] for p in PERMISSION_CATALOG
) - RESERVED_PERMISSIONS

# Permissions common to every role that can view a brand's data.
_READ_BUNDLE = {
    P.METRICS_READ,
    P.INSIGHTS_READ,
    P.BRAND_READ,
}

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    Role.SUPER_ADMIN: frozenset(
        _READ_BUNDLE
        | {
            P.EXPORT_CREATE,
            P.SYNC_TRIGGER,
            P.SYNC_READ,
            P.BRAND_UPDATE,
            P.BRAND_CREATE,
            P.BRAND_DELETE,
            P.INTEGRATION_MANAGE,
            P.USER_READ,
            P.USER_INVITE,
            P.USER_UPDATE,
            P.USER_REMOVE,
            P.AUDIT_READ,
            P.ROLE_MANAGE,
            P.PLATFORM_MANAGE,
            P.IMPERSONATE,
        }
    ),
    Role.ADMIN: frozenset(
        _READ_BUNDLE
        | {
            P.EXPORT_CREATE,
            P.SYNC_TRIGGER,
            P.SYNC_READ,
            P.BRAND_UPDATE,
            P.BRAND_CREATE,
            P.INTEGRATION_MANAGE,
            P.USER_READ,
            P.USER_INVITE,
            P.USER_UPDATE,
            P.USER_REMOVE,
            P.AUDIT_READ,
        }
    ),
    Role.BRAND_MANAGER: frozenset(
        _READ_BUNDLE
        | {
            P.EXPORT_CREATE,
            P.SYNC_TRIGGER,
            P.SYNC_READ,
            P.BRAND_UPDATE,
            P.USER_READ,
            P.USER_INVITE,
            P.USER_UPDATE,
            P.USER_REMOVE,
        }
    ),
    Role.ANALYST: frozenset(
        _READ_BUNDLE
        | {
            P.EXPORT_CREATE,
            P.SYNC_TRIGGER,
            P.SYNC_READ,
        }
    ),
    Role.VIEWER: frozenset(_READ_BUNDLE),
}


def has_permission(role: str, permission: str) -> bool:
    return permission in ROLE_PERMISSIONS.get(role, frozenset())


def permissions_for(role: str) -> frozenset[str]:
    return ROLE_PERMISSIONS.get(role, frozenset())


def sees_all_brands(role: str) -> bool:
    """True if the role's data scope spans every brand (brand_ids is null)."""
    return role in _ALL_BRAND_ROLES


def rank(role: str) -> int:
    return ROLE_RANK.get(role, 0)


def can_manage_role(actor_role: str, target_role: str) -> bool:
    """Escalation guard: an actor may only grant/modify strictly-lower ranks.

    Built-in fallback only — the runtime path uses ``auth.roles`` (the DB-backed
    registry) so custom roles' ranks participate too."""
    return rank(actor_role) > rank(target_role)


# --------------------------------------------------------------------------- #
# Built-in role definitions — seeded into the ``roles`` collection as immutable
# ``system`` roles. Custom roles are added on top and are fully editable.
# --------------------------------------------------------------------------- #
BUILTIN_ROLE_DEFS: list[dict] = [
    {
        "key": key,
        "name": {
            Role.SUPER_ADMIN: "Super Admin",
            Role.ADMIN: "Admin",
            Role.BRAND_MANAGER: "Brand Manager",
            Role.ANALYST: "Analyst",
            Role.VIEWER: "Viewer",
        }[key],
        "rank": ROLE_RANK[key],
        "permissions": sorted(ROLE_PERMISSIONS[key]),
        "all_brands": key in _ALL_BRAND_ROLES,
        "system": True,
    }
    for key in ALL_ROLES
]
