export interface HbarItem {
  label: string;
  value: number;
}

/** Horizontal-bar list widget (sales by product, sessions by location, etc.). */
export function HbarList({
  items,
  format,
  color = "var(--color-c1)",
}: {
  items: HbarItem[];
  format: (n: number) => string;
  color?: string;
}) {
  const max = Math.max(1, ...items.map((i) => Math.abs(i.value)));
  return (
    <div className="flex flex-col gap-3">
      {items.map((item, idx) => (
        <div key={`${item.label}-${idx}`}>
          <div className="mb-1 flex items-baseline justify-between gap-3">
            <span className="truncate text-sm text-text">{item.label}</span>
            <span className="shrink-0 text-sm font-semibold text-muted tabular-nums">
              {format(item.value)}
            </span>
          </div>
          <div className="h-2 overflow-hidden rounded-full bg-surface-2">
            <div
              className="h-full rounded-full"
              style={{
                width: `${(Math.abs(item.value) / max) * 100}%`,
                backgroundColor: color,
              }}
            />
          </div>
        </div>
      ))}
      {items.length === 0 && (
        <div className="py-6 text-center text-sm text-muted">No data</div>
      )}
    </div>
  );
}
