import { useMemo, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { mutate, type PermissionInfo, type RoleDef } from "../lib/api";
import { useAuth } from "../lib/auth";
import { usePermissionCatalog, useRoles } from "../lib/roles";
import { Card } from "../components/ui/Card";
import { Icon } from "../components/ui/Icon";
import { cn } from "../lib/cn";

export function Roles() {
  const { me } = useAuth();
  const { roles } = useRoles();
  const qc = useQueryClient();
  const [editing, setEditing] = useState<RoleDef | null>(null);
  const [creating, setCreating] = useState(false);

  const { data: catalog = [] } = usePermissionCatalog(true);

  const invalidate = () => {
    void qc.invalidateQueries({ queryKey: ["/roles"] });
  };

  const del = useMutation({
    mutationFn: (key: string) => mutate(`/roles/${key}`, "DELETE"),
    onSuccess: invalidate,
    onError: (err) => alert(err instanceof Error ? err.message : "Delete failed"),
  });

  const myRank = me?.role_rank ?? 0;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold text-text">Roles</h2>
          <p className="text-sm text-muted">
            Built-in roles are fixed. Create custom roles and choose their
            permissions — all custom roles are scoped to assigned brands.
          </p>
        </div>
        <button
          onClick={() => setCreating(true)}
          className="inline-flex items-center gap-2 rounded-lg bg-teal px-3 py-2 text-sm font-semibold text-bg hover:opacity-90"
        >
          <Icon name="shield" size={16} />
          New role
        </button>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        {roles.map((r) => (
          <Card key={r.key}>
            <div className="mb-2 flex items-start justify-between">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-text">{r.name}</span>
                  <span
                    className={cn(
                      "rounded-full px-2 py-0.5 text-[11px]",
                      r.system ? "bg-surface-2 text-muted" : "bg-teal/15 text-teal",
                    )}
                  >
                    {r.system ? "built-in" : "custom"}
                  </span>
                </div>
                <div className="text-xs text-muted">
                  rank {r.rank} · {r.all_brands ? "all brands" : "brand-scoped"} ·{" "}
                  {r.user_count} user{r.user_count === 1 ? "" : "s"}
                </div>
              </div>
              {!r.system && (
                <div className="flex gap-2">
                  <button
                    onClick={() => setEditing(r)}
                    className="rounded-lg border border-border px-2 py-1 text-xs text-muted hover:text-text"
                  >
                    Edit
                  </button>
                  <button
                    onClick={() => {
                      if (confirm(`Delete role “${r.name}”?`)) del.mutate(r.key);
                    }}
                    className="rounded-lg border border-red-500/40 px-2 py-1 text-xs text-red-400 hover:bg-red-500/10"
                  >
                    Delete
                  </button>
                </div>
              )}
            </div>
            <div className="flex flex-wrap gap-1">
              {r.permissions.length === 0 && (
                <span className="text-xs text-muted">No permissions</span>
              )}
              {r.permissions.map((p) => (
                <span
                  key={p}
                  className="rounded-md border border-border bg-bg px-1.5 py-0.5 text-[11px] text-muted"
                >
                  {catalog.find((c) => c.key === p)?.label ?? p}
                </span>
              ))}
            </div>
          </Card>
        ))}
      </div>

      {(creating || editing) && (
        <RoleEditor
          catalog={catalog}
          role={editing}
          maxRank={myRank - 1}
          onClose={() => {
            setCreating(false);
            setEditing(null);
          }}
          onDone={() => {
            setCreating(false);
            setEditing(null);
            invalidate();
          }}
        />
      )}
    </div>
  );
}

function RoleEditor({
  catalog,
  role,
  maxRank,
  onClose,
  onDone,
}: {
  catalog: PermissionInfo[];
  role: RoleDef | null; // null = create
  maxRank: number;
  onClose: () => void;
  onDone: () => void;
}) {
  const isEdit = !!role;
  const [name, setName] = useState(role?.name ?? "");
  const [key, setKey] = useState(role?.key ?? "");
  const [rank, setRank] = useState<number>(role?.rank ?? Math.max(1, Math.min(maxRank, 30)));
  const [perms, setPerms] = useState<string[]>(role?.permissions ?? ["metrics:read"]);
  const [error, setError] = useState<string | null>(null);

  const groups = useMemo(() => {
    const g: Record<string, PermissionInfo[]> = {};
    for (const p of catalog) (g[p.group] ??= []).push(p);
    return g;
  }, [catalog]);

  const save = useMutation({
    mutationFn: () =>
      isEdit
        ? mutate(`/roles/${role!.key}`, "PATCH", { name, rank, permissions: perms })
        : mutate("/roles", "POST", {
            key: key.trim().toLowerCase(),
            name: name.trim(),
            rank,
            permissions: perms,
          }),
    onSuccess: onDone,
    onError: (err) => setError(err instanceof Error ? err.message : "Save failed"),
  });

  const toggle = (p: string) =>
    setPerms((prev) => (prev.includes(p) ? prev.filter((x) => x !== p) : [...prev, p]));

  const INPUT = "w-full rounded-lg border border-border bg-bg px-3 py-2 text-sm text-text";

  return (
    <div className="fixed inset-0 z-30 flex items-center justify-center bg-black/50 px-4 py-8">
      <Card className="max-h-full w-full max-w-lg overflow-y-auto">
        <div className="mb-4 flex items-center justify-between">
          <h3 className="text-base font-semibold text-text">
            {isEdit ? `Edit “${role!.name}”` : "New role"}
          </h3>
          <button onClick={onClose} className="text-muted hover:text-text">
            <Icon name="x" size={18} />
          </button>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            setError(null);
            save.mutate();
          }}
          className="space-y-4"
        >
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-sm font-medium text-text">Name</label>
              <input value={name} onChange={(e) => setName(e.target.value)} required className={INPUT} />
            </div>
            {!isEdit && (
              <div>
                <label className="mb-1 block text-sm font-medium text-text">Key (slug)</label>
                <input
                  value={key}
                  onChange={(e) => setKey(e.target.value)}
                  placeholder="growth_lead"
                  required
                  className={INPUT}
                />
              </div>
            )}
          </div>

          <div>
            <label className="mb-1 block text-sm font-medium text-text">
              Rank ({rank}) — must be below your own
            </label>
            <input
              type="range"
              min={1}
              max={Math.max(1, maxRank)}
              value={rank}
              onChange={(e) => setRank(Number(e.target.value))}
              className="w-full"
            />
            <p className="text-xs text-muted">
              Higher rank can manage lower-ranked users. Determines who can assign
              this role.
            </p>
          </div>

          <div>
            <label className="mb-2 block text-sm font-medium text-text">Permissions</label>
            <div className="space-y-3">
              {Object.entries(groups).map(([group, items]) => (
                <div key={group}>
                  <div className="mb-1 text-xs uppercase tracking-wide text-muted">{group}</div>
                  <div className="grid grid-cols-1 gap-1 sm:grid-cols-2">
                    {items.map((p) => (
                      <label key={p.key} className="flex items-center gap-2 text-sm text-text">
                        <input
                          type="checkbox"
                          checked={perms.includes(p.key)}
                          onChange={() => toggle(p.key)}
                        />
                        {p.label}
                      </label>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {error && (
            <div className="rounded-lg border border-red-500/40 bg-red-500/10 px-3 py-2 text-sm text-red-400">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={save.isPending}
            className="w-full rounded-lg bg-teal px-4 py-2 text-sm font-semibold text-bg hover:opacity-90 disabled:opacity-60"
          >
            {save.isPending ? "Saving…" : isEdit ? "Save changes" : "Create role"}
          </button>
        </form>
      </Card>
    </div>
  );
}
