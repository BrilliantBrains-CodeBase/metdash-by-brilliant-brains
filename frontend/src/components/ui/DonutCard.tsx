import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip } from "recharts";
import { CHART_COLORS } from "./Card";
import { useReducedMotion } from "../../lib/useReducedMotion";

export interface DonutSlice {
  name: string;
  value: number;
}

export function Donut({
  data,
  format,
}: {
  data: DonutSlice[];
  format: (n: number) => string;
}) {
  const total = data.reduce((s, d) => s + d.value, 0);
  const reduced = useReducedMotion();
  return (
    <div className="flex flex-col items-start gap-4 sm:flex-row sm:items-center sm:gap-6">
      <div className="h-40 w-40 shrink-0">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={data}
              dataKey="value"
              nameKey="name"
              innerRadius={48}
              outerRadius={72}
              paddingAngle={2}
              stroke="none"
              isAnimationActive={!reduced}
            >
              {data.map((_, i) => (
                <Cell key={i} fill={CHART_COLORS[i % CHART_COLORS.length]} />
              ))}
            </Pie>
            <Tooltip
              contentStyle={{
                background: "var(--color-popover)",
                border: "1px solid var(--color-border)",
                borderRadius: 10,
                color: "var(--color-text)",
              }}
              formatter={(v: number) => format(v)}
            />
          </PieChart>
        </ResponsiveContainer>
      </div>
      <div className="flex flex-col gap-2">
        {data.map((d, i) => (
          <div key={d.name} className="flex items-center gap-2 text-sm">
            <span
              className="h-2.5 w-2.5 rounded-sm"
              style={{ backgroundColor: CHART_COLORS[i % CHART_COLORS.length] }}
            />
            <span className="text-text">{d.name}</span>
            <span className="text-muted tabular-nums">
              {format(d.value)}
              {total > 0 && (
                <span className="ml-1 text-xs">
                  ({((d.value / total) * 100).toFixed(0)}%)
                </span>
              )}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
