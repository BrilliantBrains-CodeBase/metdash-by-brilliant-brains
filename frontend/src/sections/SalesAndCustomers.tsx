import {
  useMetric,
  type Period,
  type SalesBreakdown,
  type Customers,
} from "../lib/api";
import { formatINR, formatNum } from "../lib/format";
import { SectionBlock } from "../components/ui/SectionBlock";
import { Card, CardTitle } from "../components/ui/Card";
import { Donut } from "../components/ui/DonutCard";
import { HbarList } from "../components/ui/HbarList";

export function SalesReconciliation({ period }: { period: Period }) {
  const { data } = useMetric<SalesBreakdown>(
    "/metrics/sales-breakdown",
    period,
  );
  const steps = data?.steps ?? [];
  return (
    <SectionBlock
      title="Sales Reconciliation"
      description="Gross → Net → Total, with discounts and returns netted out."
    >
      <Card>
        <div className="divide-y divide-border">
          {steps.map((s) => {
            const emphasis =
              s.kind === "total" || s.kind === "subtotal"
                ? "font-semibold text-text"
                : "text-muted";
            const valueColor =
              s.kind === "negative"
                ? "text-negative"
                : s.kind === "total"
                  ? "text-teal"
                  : "text-text";
            return (
              <div
                key={s.label}
                className={`flex items-center justify-between py-3 ${emphasis}`}
              >
                <span>{s.label}</span>
                <span className={`tabular-nums ${valueColor}`}>
                  {formatINR(s.value)}
                </span>
              </div>
            );
          })}
        </div>
      </Card>
    </SectionBlock>
  );
}

export function CustomerIntelligence({ period }: { period: Period }) {
  const { data } = useMetric<Customers>("/metrics/customers", period);
  return (
    <SectionBlock
      title="Customer Intelligence"
      description="New vs. returning revenue and order split, plus the acquisition cohort · based on order records (may differ slightly from Shopify)."
    >
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card>
          <CardTitle>Revenue Split</CardTitle>
          <Donut
            data={(data?.revenue_split ?? []).map((s) => ({
              name: s.label,
              value: s.value,
            }))}
            format={formatINR}
          />
        </Card>
        <Card>
          <CardTitle>Order Split</CardTitle>
          <HbarList
            items={(data?.order_split ?? []).map((s) => ({
              label: s.label,
              value: s.value,
            }))}
            format={formatNum}
            color="var(--color-c2)"
          />
        </Card>
        <Card>
          <CardTitle>Customer Cohort</CardTitle>
          <div className="flex flex-col gap-4">
            <CohortRow
              label="New customers"
              value={formatNum(data?.cohort.new_customers ?? 0)}
            />
            <CohortRow
              label="Returning customers"
              value={formatNum(data?.cohort.returning_customers ?? 0)}
            />
            <CohortRow
              label="Repeat rate"
              value={`${((data?.cohort.repeat_rate ?? 0) * 100).toFixed(1)}%`}
            />
          </div>
        </Card>
      </div>
    </SectionBlock>
  );
}

function CohortRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between border-b border-border pb-3 last:border-0">
      <span className="text-sm text-muted">{label}</span>
      <span className="text-lg font-bold text-text tabular-nums">{value}</span>
    </div>
  );
}
