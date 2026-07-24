import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  ResponsiveContainer,
  Tooltip,
  CartesianGrid,
} from "recharts";
import {
  useMetric,
  type Period,
  type Returns,
  type OrdersByHour,
  type Insights,
} from "../lib/api";
import { formatINR, formatNum, formatPct } from "../lib/format";
import { SectionBlock } from "../components/ui/SectionBlock";
import { Card } from "../components/ui/Card";
import { KpiCard } from "../components/ui/KpiCard";
import { InsightsCard } from "../components/ui/InsightsCard";
import { useReducedMotion } from "../lib/useReducedMotion";

function hourLabel(h: number): string {
  if (h === 0) return "12a";
  if (h === 12) return "12p";
  return h < 12 ? `${h}a` : `${h - 12}p`;
}

export function ReturnsDashboard({ period }: { period: Period }) {
  const { data } = useMetric<Returns>("/metrics/returns", period);
  const orderCount = data?.order_count ?? 0;
  const withReturns = data?.orders_with_returns ?? 0;
  const orderReturnRate = orderCount > 0 ? (withReturns / orderCount) * 100 : 0;
  return (
    <SectionBlock
      title="Returns &amp; Refund Dashboard"
      description="Reversal value and return rates for the period."
    >
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <KpiCard
          label="Reversal Value"
          value={formatINR(data?.returns_value ?? 0)}
          accent="negative"
        />
        <KpiCard
          label="Return Rate (value)"
          value={formatPct((data?.return_rate ?? 0) * 100)}
        />
        <KpiCard
          label="Orders With Returns"
          value={`${formatNum(withReturns)} (${orderReturnRate.toFixed(1)}%)`}
        />
      </div>
    </SectionBlock>
  );
}

export function OrdersByHourChart({ period }: { period: Period }) {
  const { data } = useMetric<OrdersByHour>("/metrics/orders-by-hour", period);
  const reduced = useReducedMotion();
  const chartData = (data?.hours ?? []).map((h) => ({
    label: hourLabel(h.hour),
    orders: h.orders,
  }));
  return (
    <SectionBlock title="Orders by Time of Day">
      <Card>
        {data && (
          <div className="mb-2 text-right text-sm text-muted">
            Peak: {hourLabel(data.peak_hour)} ({formatNum(data.peak_orders)}{" "}
            orders)
          </div>
        )}
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData}>
              <CartesianGrid
                strokeDasharray="3 3"
                stroke="var(--color-border)"
                vertical={false}
              />
              <XAxis
                dataKey="label"
                stroke="var(--color-muted)"
                fontSize={11}
                interval={2}
              />
              <YAxis
                stroke="var(--color-muted)"
                fontSize={11}
                allowDecimals={false}
              />
              <Tooltip
                cursor={{ fill: "var(--color-surface-2)" }}
                contentStyle={{
                  background: "var(--color-popover)",
                  border: "1px solid var(--color-border)",
                  borderRadius: 10,
                  color: "var(--color-text)",
                }}
              />
              <Bar
                dataKey="orders"
                fill="var(--color-c1)"
                radius={[4, 4, 0, 0]}
                isAnimationActive={!reduced}
              />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Card>
    </SectionBlock>
  );
}

export function AiInsights() {
  const { data } = useMetric<Insights>("/insights", "30d");
  // /insights ignores period; keyed once. Reuse the hook for caching.
  return (
    <SectionBlock title="AI Insights">
      <InsightsCard insights={data} />
    </SectionBlock>
  );
}
