import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { get, mutate, type Brand } from "../lib/api";
import { useAuth } from "../lib/auth";
import { Permission } from "../lib/permissions";
import { Card } from "../components/ui/Card";
import { Icon } from "../components/ui/Icon";
import { cn } from "../lib/cn";

export function Brands() {
  const { can } = useAuth();
  const qc = useQueryClient();
  const [createOpen, setCreateOpen] = useState(false);

  const { data: brands = [] } = useQuery<Brand[]>({
    queryKey: ["/brands"],
    queryFn: () => get<Brand[]>("/brands"),
  });

  const invalidate = () => void qc.invalidateQueries({ queryKey: ["/brands"] });

  const patchBrand = useMutation({
    mutationFn: (v: { id: string; body: Record<string, unknown> }) =>
      mutate(`/brands/${v.id}`, "PATCH", v.body),
    onSuccess: invalidate,
  });

  const canUpdate = can(Permission.BRAND_UPDATE);
  const canCreate = can(Permission.BRAND_CREATE);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-text">Brands</h2>
        {canCreate && (
          <button
            onClick={() => setCreateOpen(true)}
            className="inline-flex items-center gap-2 rounded-lg bg-teal px-3 py-2 text-sm font-semibold text-bg hover:opacity-90"
          >
            <Icon name="settings" size={16} />
            Add brand
          </button>
        )}
      </div>

      <Card className="overflow-x-auto p-0">
        <table className="w-full min-w-[640px] text-sm">
          <thead>
            <tr className="border-b border-border text-left text-xs uppercase tracking-wide text-muted">
              <th className="px-4 py-3 font-medium">Brand</th>
              <th className="px-4 py-3 font-medium">ID</th>
              <th className="px-4 py-3 font-medium">Currency</th>
              <th className="px-4 py-3 font-medium">Timezone</th>
              <th className="px-4 py-3 font-medium">Status</th>
              <th className="px-4 py-3 font-medium" />
            </tr>
          </thead>
          <tbody>
            {brands.map((b) => (
              <tr key={b.client_id} className="border-b border-border/60">
                <td className="px-4 py-3 font-medium text-text">{b.name}</td>
                <td className="px-4 py-3 text-muted">{b.client_id}</td>
                <td className="px-4 py-3 text-muted">{b.currency}</td>
                <td className="px-4 py-3 text-muted">{b.timezone}</td>
                <td className="px-4 py-3">
                  <span
                    className={cn(
                      "rounded-full px-2 py-0.5 text-xs",
                      b.status === "active"
                        ? "bg-teal/15 text-teal"
                        : "bg-surface-2 text-muted",
                    )}
                  >
                    {b.status}
                  </span>
                </td>
                <td className="px-4 py-3 text-right">
                  {canUpdate && (
                    <button
                      onClick={() =>
                        patchBrand.mutate({
                          id: b.client_id,
                          body: { status: b.status === "active" ? "disabled" : "active" },
                        })
                      }
                      className="rounded-lg border border-border px-2 py-1 text-xs text-muted hover:text-text"
                    >
                      {b.status === "active" ? "Disable" : "Enable"}
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>

      {createOpen && (
        <CreateBrandModal
          onClose={() => setCreateOpen(false)}
          onDone={() => {
            setCreateOpen(false);
            invalidate();
          }}
        />
      )}
    </div>
  );
}

function CreateBrandModal({
  onClose,
  onDone,
}: {
  onClose: () => void;
  onDone: () => void;
}) {
  const [clientId, setClientId] = useState("");
  const [name, setName] = useState("");
  const [currency, setCurrency] = useState("INR");
  const [timezone, setTimezone] = useState("Asia/Kolkata");
  const [error, setError] = useState<string | null>(null);

  const create = useMutation({
    mutationFn: () =>
      mutate("/brands", "POST", {
        client_id: clientId.trim().toLowerCase(),
        name: name.trim(),
        currency,
        timezone,
      }),
    onSuccess: onDone,
    onError: (err) => setError(err instanceof Error ? err.message : "Failed"),
  });

  const INPUT =
    "w-full rounded-lg border border-border bg-bg px-3 py-2 text-sm text-text";

  return (
    <div className="fixed inset-0 z-30 flex items-center justify-center bg-black/50 px-4">
      <Card className="w-full max-w-md">
        <div className="mb-4 flex items-center justify-between">
          <h3 className="text-base font-semibold text-text">Add brand</h3>
          <button onClick={onClose} className="text-muted hover:text-text">
            <Icon name="x" size={18} />
          </button>
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            setError(null);
            create.mutate();
          }}
          className="space-y-4"
        >
          <div>
            <label className="mb-1 block text-sm font-medium text-text">Brand ID (slug)</label>
            <input
              value={clientId}
              onChange={(e) => setClientId(e.target.value)}
              placeholder="e.g. acme"
              required
              className={INPUT}
            />
          </div>
          <div>
            <label className="mb-1 block text-sm font-medium text-text">Display name</label>
            <input value={name} onChange={(e) => setName(e.target.value)} required className={INPUT} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-sm font-medium text-text">Currency</label>
              <input value={currency} onChange={(e) => setCurrency(e.target.value)} className={INPUT} />
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-text">Timezone</label>
              <input value={timezone} onChange={(e) => setTimezone(e.target.value)} className={INPUT} />
            </div>
          </div>

          <p className="rounded-lg border border-border bg-bg px-3 py-2 text-xs text-muted">
            Note: this registers the brand for access &amp; display. Connecting its
            Shopify data source is a separate step.
          </p>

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
            {create.isPending ? "Creating…" : "Create brand"}
          </button>
        </form>
      </Card>
    </div>
  );
}
