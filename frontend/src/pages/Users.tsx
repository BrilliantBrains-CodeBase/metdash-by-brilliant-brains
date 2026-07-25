import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { get, mutate, type Invitation, type RoleDef, type UserRow } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useBrand } from "../lib/brand";
import { assignable, roleLabel, useRoles } from "../lib/roles";
import { Card } from "../components/ui/Card";
import { Icon } from "../components/ui/Icon";
import { cn } from "../lib/cn";

export function Users() {
  const { me } = useAuth();
  const { brands } = useBrand();
  const { roles, byKey } = useRoles();
  const qc = useQueryClient();
  const [inviteOpen, setInviteOpen] = useState(false);

  const { data: users = [] } = useQuery<UserRow[]>({
    queryKey: ["/users"],
    queryFn: () => get<UserRow[]>("/users"),
  });
  const { data: invites = [] } = useQuery<Invitation[]>({
    queryKey: ["/invitations"],
    queryFn: () => get<Invitation[]>("/invitations"),
  });

  const invalidate = () => {
    void qc.invalidateQueries({ queryKey: ["/users"] });
    void qc.invalidateQueries({ queryKey: ["/invitations"] });
  };

  const patchUser = useMutation({
    mutationFn: (v: { id: string; body: Record<string, unknown> }) =>
      mutate(`/users/${v.id}`, "PATCH", v.body),
    onSuccess: invalidate,
  });
  const removeUser = useMutation({
    mutationFn: (id: string) => mutate(`/users/${id}`, "DELETE"),
    onSuccess: invalidate,
  });
  const revokeInvite = useMutation({
    mutationFn: (id: string) => mutate(`/invitations/${id}`, "DELETE"),
    onSuccess: invalidate,
  });

  const myRank = me?.role_rank ?? 0;
  const rankOf = (key: string) => byKey.get(key)?.rank ?? 0;
  const canManage = (u: UserRow) =>
    u.id !== me?.user_id && rankOf(u.role) < myRank;
  const assignableRoles = assignable(roles, myRank);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-text">Users</h2>
        <button
          onClick={() => setInviteOpen(true)}
          className="inline-flex items-center gap-2 rounded-lg bg-teal px-3 py-2 text-sm font-semibold text-bg hover:opacity-90"
        >
          <Icon name="users" size={16} />
          Invite user
        </button>
      </div>

      <Card className="overflow-x-auto p-0">
        <table className="w-full min-w-[720px] text-sm">
          <thead>
            <tr className="border-b border-border text-left text-xs uppercase tracking-wide text-muted">
              <th className="px-4 py-3 font-medium">User</th>
              <th className="px-4 py-3 font-medium">Role</th>
              <th className="px-4 py-3 font-medium">Brands</th>
              <th className="px-4 py-3 font-medium">Status</th>
              <th className="px-4 py-3 font-medium">Last login</th>
              <th className="px-4 py-3 font-medium" />
            </tr>
          </thead>
          <tbody>
            {users.map((u) => (
              <tr key={u.id} className="border-b border-border/60">
                <td className="px-4 py-3">
                  <div className="font-medium text-text">{u.name}</div>
                  <div className="text-xs text-muted">{u.email}</div>
                </td>
                <td className="px-4 py-3">
                  {canManage(u) && me ? (
                    <select
                      value={u.role}
                      onChange={(e) => {
                        const target = byKey.get(e.target.value);
                        patchUser.mutate({
                          id: u.id,
                          body: {
                            role: e.target.value,
                            // All-brand roles take null; scoped roles keep the
                            // user's brands. Backend re-validates either way.
                            brand_ids: target?.all_brands ? null : u.brand_ids ?? [],
                          },
                        });
                      }}
                      className="rounded-lg border border-border bg-bg px-2 py-1 text-sm text-text"
                    >
                      {[
                        byKey.get(u.role),
                        ...assignableRoles.filter((r) => r.key !== u.role),
                      ]
                        .filter((r): r is RoleDef => !!r)
                        .map((r) => (
                          <option key={r.key} value={r.key}>
                            {r.name}
                          </option>
                        ))}
                    </select>
                  ) : (
                    <span className="text-muted">{roleLabel(byKey, u.role)}</span>
                  )}
                </td>
                <td className="px-4 py-3 text-muted">
                  {u.brand_ids === null ? "All brands" : u.brand_ids.join(", ") || "—"}
                </td>
                <td className="px-4 py-3">
                  <span
                    className={cn(
                      "rounded-full px-2 py-0.5 text-xs",
                      u.status === "active"
                        ? "bg-teal/15 text-teal"
                        : "bg-surface-2 text-muted",
                    )}
                  >
                    {u.status}
                  </span>
                  {u.must_change_password && (
                    <span className="ml-2 text-xs text-muted">(pending)</span>
                  )}
                </td>
                <td className="px-4 py-3 text-xs text-muted">
                  {u.last_login_at
                    ? new Date(u.last_login_at).toLocaleDateString()
                    : "never"}
                </td>
                <td className="px-4 py-3 text-right">
                  {canManage(u) && (
                    <div className="flex justify-end gap-2">
                      <button
                        onClick={() =>
                          patchUser.mutate({
                            id: u.id,
                            body: { status: u.status === "active" ? "disabled" : "active" },
                          })
                        }
                        className="rounded-lg border border-border px-2 py-1 text-xs text-muted hover:text-text"
                      >
                        {u.status === "active" ? "Disable" : "Enable"}
                      </button>
                      <button
                        onClick={() => {
                          if (confirm(`Remove ${u.email}?`)) removeUser.mutate(u.id);
                        }}
                        className="rounded-lg border border-red-500/40 px-2 py-1 text-xs text-red-400 hover:bg-red-500/10"
                      >
                        Remove
                      </button>
                    </div>
                  )}
                </td>
              </tr>
            ))}
            {users.length === 0 && (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-muted">
                  No users yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </Card>

      {invites.length > 0 && (
        <Card>
          <h3 className="mb-3 text-base font-semibold text-text">Pending invitations</h3>
          <ul className="space-y-2">
            {invites.map((inv) => (
              <li
                key={inv.id}
                className="flex items-center justify-between rounded-lg border border-border bg-bg px-3 py-2 text-sm"
              >
                <div>
                  <span className="text-text">{inv.email}</span>
                  <span className="ml-2 text-xs text-muted">
                    {roleLabel(byKey, inv.role)}
                    {inv.brand_ids ? ` · ${inv.brand_ids.join(", ")}` : ""}
                  </span>
                </div>
                <button
                  onClick={() => revokeInvite.mutate(inv.id)}
                  className="text-xs text-muted hover:text-red-400"
                >
                  Revoke
                </button>
              </li>
            ))}
          </ul>
        </Card>
      )}

      {inviteOpen && me && (
        <InviteModal
          assignable={assignableRoles}
          brands={brands.map((b) => ({ id: b.client_id, name: b.name }))}
          onClose={() => setInviteOpen(false)}
          onDone={() => {
            setInviteOpen(false);
            invalidate();
          }}
        />
      )}
    </div>
  );
}

function InviteModal({
  assignable,
  brands,
  onClose,
  onDone,
}: {
  assignable: RoleDef[];
  brands: { id: string; name: string }[];
  onClose: () => void;
  onDone: () => void;
}) {
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<string>(assignable[assignable.length - 1]?.key ?? "");
  const [brandIds, setBrandIds] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [link, setLink] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  // A role is brand-scoped unless it explicitly sees all brands.
  const scoped = !assignable.find((r) => r.key === role)?.all_brands;
  const inviteLink = useMemo(
    () => (link ? `${window.location.origin}/accept-invite?token=${link}` : null),
    [link],
  );

  const create = useMutation({
    mutationFn: () =>
      mutate<{ token: string }>("/invitations", "POST", {
        email: email.trim(),
        role,
        brand_ids: scoped ? brandIds : null,
      }),
    onSuccess: (data) => setLink(data.token),
    onError: (err) => setError(err instanceof Error ? err.message : "Failed"),
  });

  return (
    <div className="fixed inset-0 z-30 flex items-center justify-center bg-black/50 px-4">
      <Card className="w-full max-w-md">
        <div className="mb-4 flex items-center justify-between">
          <h3 className="text-base font-semibold text-text">Invite user</h3>
          <button onClick={onClose} className="text-muted hover:text-text">
            <Icon name="x" size={18} />
          </button>
        </div>

        {inviteLink ? (
          <div className="space-y-3">
            <p className="text-sm text-muted">
              Invitation created. Send this one-time link to <b>{email}</b> — it
              expires in 7 days and works once.
            </p>
            <div className="flex items-center gap-2">
              <input
                readOnly
                value={inviteLink}
                className="w-full rounded-lg border border-border bg-bg px-3 py-2 text-xs text-text"
              />
              <button
                onClick={() => {
                  void navigator.clipboard.writeText(inviteLink);
                  setCopied(true);
                }}
                className="inline-flex shrink-0 items-center gap-1 rounded-lg bg-teal px-3 py-2 text-xs font-semibold text-bg"
              >
                <Icon name="copy" size={14} />
                {copied ? "Copied" : "Copy"}
              </button>
            </div>
            <button
              onClick={onDone}
              className="w-full rounded-lg border border-border px-4 py-2 text-sm text-text hover:bg-surface-2"
            >
              Done
            </button>
          </div>
        ) : (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              setError(null);
              if (scoped && brandIds.length === 0) {
                setError("Select at least one brand for this role");
                return;
              }
              create.mutate();
            }}
            className="space-y-4"
          >
            <div>
              <label className="mb-1 block text-sm font-medium text-text">Email</label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                className="w-full rounded-lg border border-border bg-bg px-3 py-2 text-sm text-text"
              />
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-text">Role</label>
              <select
                value={role}
                onChange={(e) => setRole(e.target.value)}
                className="w-full rounded-lg border border-border bg-bg px-3 py-2 text-sm text-text"
              >
                {assignable.map((r) => (
                  <option key={r.key} value={r.key}>
                    {r.name}
                  </option>
                ))}
              </select>
            </div>
            {scoped && (
              <div>
                <label className="mb-1 block text-sm font-medium text-text">Brands</label>
                <div className="max-h-40 space-y-1 overflow-auto rounded-lg border border-border bg-bg p-2">
                  {brands.map((b) => (
                    <label key={b.id} className="flex items-center gap-2 text-sm text-text">
                      <input
                        type="checkbox"
                        checked={brandIds.includes(b.id)}
                        onChange={(e) =>
                          setBrandIds((prev) =>
                            e.target.checked
                              ? [...prev, b.id]
                              : prev.filter((x) => x !== b.id),
                          )
                        }
                      />
                      {b.name}
                    </label>
                  ))}
                </div>
              </div>
            )}

            {error && (
              <div className="rounded-lg border border-red-500/40 bg-red-500/10 px-3 py-2 text-sm text-red-400">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={create.isPending}
              className="w-full rounded-lg bg-teal px-4 py-2 text-sm font-semibold text-bg hover:opacity-90 disabled:opacity-60"
            >
              {create.isPending ? "Creating…" : "Create invitation"}
            </button>
          </form>
        )}
      </Card>
    </div>
  );
}
