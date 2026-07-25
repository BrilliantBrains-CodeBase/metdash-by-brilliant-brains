import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../lib/auth";
import { Permission, ROLE_LABELS } from "../lib/permissions";
import { cn } from "../lib/cn";
import { Icon } from "../components/ui/Icon";

const NAV = [
  { to: "/settings/users", label: "Users", icon: "users", perm: Permission.USER_READ },
  { to: "/settings/roles", label: "Roles", icon: "shield", perm: Permission.ROLE_MANAGE },
  { to: "/settings/brands", label: "Brands", icon: "settings", perm: Permission.BRAND_READ },
  { to: "/settings/audit", label: "Audit log", icon: "scroll", perm: Permission.AUDIT_READ },
];

export function SettingsLayout() {
  const { me, can } = useAuth();
  const navigate = useNavigate();

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-20 border-b border-border bg-bg/85 backdrop-blur">
        <div className="mx-auto flex max-w-[1400px] items-center gap-4 px-6 py-4">
          <button
            onClick={() => navigate("/")}
            className="inline-flex items-center gap-2 rounded-lg px-2 py-1 text-sm text-muted hover:bg-surface-2 hover:text-text"
          >
            <Icon name="chart" size={18} />
            Dashboard
          </button>
          <span className="text-lg font-semibold text-text">Settings</span>
          {me && (
            <span className="ml-auto rounded-full border border-border bg-surface px-3 py-1 text-xs text-muted">
              {me.name} · {ROLE_LABELS[me.role]}
            </span>
          )}
        </div>
      </header>

      <main className="mx-auto max-w-[1400px] px-6 py-6">
        <nav className="mb-6 flex gap-2">
          {NAV.filter((n) => can(n.perm)).map((n) => (
            <NavLink
              key={n.to}
              to={n.to}
              className={({ isActive }) =>
                cn(
                  "inline-flex items-center gap-2 rounded-full border px-4 py-2 text-sm font-medium transition-colors",
                  isActive
                    ? "border-teal bg-teal text-bg"
                    : "border-border bg-surface text-text hover:bg-surface-2",
                )
              }
            >
              <Icon name={n.icon} size={16} />
              {n.label}
            </NavLink>
          ))}
        </nav>
        <Outlet />
      </main>
    </div>
  );
}
