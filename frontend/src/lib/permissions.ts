// UI mirror of the backend role->permission matrix. This decides ONLY what to
// render (nav items, buttons, route guards). The backend is authoritative:
// every request is independently checked, so a stale/forged copy here can hide
// or show controls but can never grant access. Keep in sync with
// backend/app/auth/permissions.py.

export const Permission = {
  METRICS_READ: "metrics:read",
  INSIGHTS_READ: "insights:read",
  BRAND_READ: "brand:read",
  EXPORT_CREATE: "export:create",
  SYNC_TRIGGER: "sync:trigger",
  SYNC_READ: "sync:read",
  BRAND_UPDATE: "brand:update",
  BRAND_CREATE: "brand:create",
  BRAND_DELETE: "brand:delete",
  INTEGRATION_MANAGE: "integration:manage",
  USER_READ: "user:read",
  USER_INVITE: "user:invite",
  USER_UPDATE: "user:update",
  USER_REMOVE: "user:remove",
  AUDIT_READ: "audit:read",
  ROLE_MANAGE: "role:manage",
  PLATFORM_MANAGE: "platform:manage",
  IMPERSONATE: "impersonate",
} as const;

// Built-in role display names, as a fallback when a role list isn't loaded.
// Custom roles carry their own name from the API — prefer `roleLabel()`.
export const ROLE_LABELS: Record<string, string> = {
  super_admin: "Super Admin",
  admin: "Admin",
  brand_manager: "Brand Manager",
  analyst: "Analyst",
  viewer: "Viewer",
};
