import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../lib/auth";
import { Icon } from "./ui/Icon";

/** Route guard. Unauthenticated -> /login; authenticated-but-forbidden -> a 403
 *  panel. A user flagged must_change_password is forced to that page first. */
export function RequirePermission({
  permission,
  children,
}: {
  permission?: string;
  children: ReactNode;
}) {
  const { me, loading, can } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center text-muted">
        <span className="h-2 w-2 animate-pulse rounded-full bg-teal" />
        <span className="ml-2 text-sm">Loading…</span>
      </div>
    );
  }

  if (!me) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }

  if (me.must_change_password && location.pathname !== "/force-password-change") {
    return <Navigate to="/force-password-change" replace />;
  }

  if (permission && !can(permission)) {
    return (
      <div className="flex min-h-[60vh] flex-col items-center justify-center gap-3 text-center">
        <div className="flex h-12 w-12 items-center justify-center rounded-full border border-border bg-surface text-muted">
          <Icon name="lock" size={22} />
        </div>
        <div className="text-lg font-semibold text-text">Access denied</div>
        <div className="max-w-sm text-sm text-muted">
          Your role doesn’t have permission to view this page. Contact an
          administrator if you think this is a mistake.
        </div>
      </div>
    );
  }

  return <>{children}</>;
}
