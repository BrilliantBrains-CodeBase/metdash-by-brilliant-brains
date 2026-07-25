import { useState } from "react";
import { useBrand } from "../lib/brand";
import { cn } from "../lib/cn";
import { Icon } from "./ui/Icon";

/** Brand selector for the header. Renders as a static label when the user can
 *  see only one brand, and as a dropdown when they can see several. */
export function BrandSwitcher() {
  const { brands, selected, selectBrand } = useBrand();
  const [open, setOpen] = useState(false);

  if (!selected) return null;

  if (brands.length <= 1) {
    return (
      <span className="text-lg font-semibold text-text">{selected.name}</span>
    );
  }

  return (
    <div className="relative">
      <button
        onClick={() => setOpen((v) => !v)}
        aria-haspopup="listbox"
        aria-expanded={open}
        className="inline-flex items-center gap-2 rounded-lg px-2 py-1 text-lg font-semibold text-text hover:bg-surface-2"
      >
        {selected.name}
        <Icon name="chevron-down" size={16} className="text-muted" />
      </button>
      {open && (
        <>
          <div className="fixed inset-0 z-10" onClick={() => setOpen(false)} />
          <ul
            role="listbox"
            className="absolute left-0 z-20 mt-1 max-h-72 w-56 overflow-auto rounded-xl border border-border bg-surface p-1 shadow-lg shadow-black/30"
          >
            {brands.map((b) => (
              <li key={b.client_id}>
                <button
                  role="option"
                  aria-selected={b.client_id === selected.client_id}
                  onClick={() => {
                    selectBrand(b.client_id);
                    setOpen(false);
                  }}
                  className={cn(
                    "flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm",
                    b.client_id === selected.client_id
                      ? "bg-surface-2 text-text"
                      : "text-muted hover:bg-surface-2 hover:text-text",
                  )}
                >
                  <span>{b.name}</span>
                  {b.status !== "active" && (
                    <span className="text-xs text-muted">{b.status}</span>
                  )}
                </button>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
