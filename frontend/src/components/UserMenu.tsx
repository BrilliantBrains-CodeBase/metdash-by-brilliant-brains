import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../lib/auth";
import { Permission, ROLE_LABELS } from "../lib/permissions";
import { cn } from "../lib/cn";
import { Icon } from "./ui/Icon";

/** Account menu: identity, role badge, settings shortcuts (permission-gated),
 *  change password, and logout. */
export function UserMenu() {
  const { me, logout, can } = useAuth();
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();

  if (!me) return null;

  const initials = (me.name || me.email)
    .split(/\s+/)
    .map((s) => s[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();

  const links: { to: string; label: string; icon: string; show: boolean }[] = [
    { to: "/settings/users", label: "Users", icon: "users", show: can(Permission.USER_READ) },
    { to: "/settings/roles", label: "Roles", icon: "shield", show: can(Permission.ROLE_MANAGE) },
    { to: "/settings/brands", label: "Brands", icon: "settings", show: can(Permission.BRAND_READ) },
    { to: "/settings/audit", label: "Audit log", icon: "scroll", show: can(Permission.AUDIT_READ) },
  ];

  return (
    <div className="relative">
      <button
        onClick={() => setOpen((v) => !v)}
        aria-haspopup="menu"
        aria-expanded={open}
        className="flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-teal to-c2 text-xs font-semibold text-bg"
        title={me.email}
      >
        {initials}
      </button>
      {open && (
        <>
          <div className="fixed inset-0 z-10" onClick={() => setOpen(false)} />
          <div
            role="menu"
            className="absolute right-0 z-20 mt-2 w-60 rounded-xl border border-border bg-surface p-1 shadow-lg shadow-black/30"
          >
            <div className="border-b border-border px-3 py-2">
              <div className="truncate text-sm font-medium text-text">{me.name}</div>
              <div className="truncate text-xs text-muted">{me.email}</div>
              <span className="mt-1 inline-block rounded-full border border-border bg-surface-2 px-2 py-0.5 text-[11px] text-muted">
                {ROLE_LABELS[me.role]}
              </span>
            </div>
            {links.filter((l) => l.show).map((l) => (
              <Link
                key={l.to}
                to={l.to}
                onClick={() => setOpen(false)}
                className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm text-muted hover:bg-surface-2 hover:text-text"
              >
                <Icon name={l.icon} size={16} />
                {l.label}
              </Link>
            ))}
            <button
              onClick={() => {
                setOpen(false);
                navigate("/force-password-change");
              }}
              className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm text-muted hover:bg-surface-2 hover:text-text"
            >
              <Icon name="lock" size={16} />
              Change password
            </button>
            <button
              onClick={() => {
                setOpen(false);
                void logout();
              }}
              className={cn(
                "flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm",
                "text-muted hover:bg-surface-2 hover:text-text",
              )}
            >
              <Icon name="log-out" size={16} />
              Log out
            </button>
          </div>
        </>
      )}
    </div>
  );
}
