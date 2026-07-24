import type { FunnelStage } from "../../lib/api";
import { formatNum } from "../../lib/format";

/** Conversion funnel: stacked horizontal bars, colored by drop-off severity.
 *  Stages with a null value (not exposed by ShopifyQL) render as "n/a". */
export function FunnelChart({ stages }: { stages: FunnelStage[] }) {
  const top = stages[0]?.value || 1;
  return (
    <div className="flex flex-col gap-4">
      {stages.map((stage, i) => {
        const val = stage.value;
        const prev = i === 0 ? val : stages[i - 1].value;
        const dropPct =
          val != null && prev != null && prev > 0
            ? ((prev - val) / prev) * 100
            : null;
        const color =
          i === 0
            ? "var(--color-c2)"
            : dropPct == null
              ? "var(--color-muted)"
              : dropPct < 40
                ? "var(--color-teal)"
                : dropPct <= 70
                  ? "var(--color-amber)"
                  : "var(--color-negative)";
        return (
          <div key={stage.label}>
            <div className="mb-1 flex items-baseline justify-between text-sm">
              <span className="text-text">{stage.label}</span>
              <span className="text-muted tabular-nums">
                {val == null ? (
                  <span className="italic">n/a</span>
                ) : (
                  <>
                    {formatNum(val)}
                    {stage.pct != null && ` · ${stage.pct.toFixed(2)}%`}
                    {i > 0 && dropPct != null && (
                      <span className="ml-2 text-negative">
                        ↓{dropPct.toFixed(0)}%
                      </span>
                    )}
                  </>
                )}
              </span>
            </div>
            <div className="h-6 overflow-hidden rounded-md bg-surface-2">
              <div
                className="h-full rounded-md transition-all"
                style={{
                  width:
                    val == null ? "0%" : `${Math.max((val / top) * 100, 1)}%`,
                  backgroundColor: color,
                }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}
