import { useQuery } from "@tanstack/react-query";
import { get, type AuditEntry } from "../lib/api";
import { Card } from "../components/ui/Card";

const ACTION_LABELS: Record<string, string> = {
  login: "Signed in",
  login_failed: "Failed sign-in",
  logout: "Signed out",
  password_changed: "Changed password",
  invite_created: "Created invite",
  invite_accepted: "Accepted invite",
  invite_revoked: "Revoked invite",
  user_updated: "Updated user",
  user_removed: "Removed user",
  user_password_set: "Reset user password",
  brand_created: "Created brand",
  brand_updated: "Updated brand",
  sync_triggered: "Triggered sync",
};

export function Audit() {
  const { data: entries = [], isLoading } = useQuery<AuditEntry[]>({
    queryKey: ["/audit"],
    queryFn: () => get<AuditEntry[]>("/audit"),
  });

  return (
    <div className="space-y-6">
      <h2 className="text-lg font-semibold text-text">Audit log</h2>
      <Card className="overflow-x-auto p-0">
        <table className="w-full min-w-[720px] text-sm">
          <thead>
            <tr className="border-b border-border text-left text-xs uppercase tracking-wide text-muted">
              <th className="px-4 py-3 font-medium">When</th>
              <th className="px-4 py-3 font-medium">Actor</th>
              <th className="px-4 py-3 font-medium">Action</th>
              <th className="px-4 py-3 font-medium">Target</th>
              <th className="px-4 py-3 font-medium">Brand</th>
              <th className="px-4 py-3 font-medium">IP</th>
            </tr>
          </thead>
          <tbody>
            {entries.map((e) => (
              <tr key={e._id} className="border-b border-border/60">
                <td className="px-4 py-3 text-xs text-muted">
                  {new Date(e.at).toLocaleString()}
                </td>
                <td className="px-4 py-3">
                  <div className="text-text">{e.actor_email ?? "—"}</div>
                  <div className="text-xs text-muted">{e.actor_role ?? ""}</div>
                </td>
                <td className="px-4 py-3 text-text">
                  {ACTION_LABELS[e.action] ?? e.action}
                </td>
                <td className="px-4 py-3 text-muted">
                  {e.target_type ? `${e.target_type}: ${e.target_id ?? ""}` : "—"}
                </td>
                <td className="px-4 py-3 text-muted">{e.brand_id ?? "—"}</td>
                <td className="px-4 py-3 text-xs text-muted">{e.ip ?? "—"}</td>
              </tr>
            ))}
            {!isLoading && entries.length === 0 && (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-muted">
                  No audit events yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </Card>
    </div>
  );
}
