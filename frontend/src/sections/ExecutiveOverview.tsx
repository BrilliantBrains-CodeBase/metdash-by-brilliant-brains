import { useMetric, type Period, type Summary } from "../lib/api";
import { formatINR, formatNum, formatPct } from "../lib/format";
import { SectionBlock } from "../components/ui/SectionBlock";
import { KpiCard } from "../components/ui/KpiCard";

export function ExecutiveOverview({ period }: { period: Period }) {
  const { data } = useMetric<Summary>("/metrics/summary", period);
  return (
    <SectionBlock
      title="Executive Sales Overview"
      description="Core Shopify sales and customer KPIs for the selected period."
    >
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <KpiCard
          label="Gross Sales"
          value={formatINR(data?.gross_sales ?? 0)}
          accent="teal"
        />
        <KpiCard label="Net Sales" value={formatINR(data?.net_sales ?? 0)} />
        <KpiCard
          label="Total Sales"
          value={formatINR(data?.total_sales ?? 0)}
        />
        <KpiCard
          label="Total Orders"
          value={formatNum(data?.order_count ?? 0)}
        />
        <KpiCard
          label="Discounts"
          value={formatINR(data?.discounts ?? 0)}
          accent="negative"
        />
        <KpiCard
          label="Sales Reversals"
          value={formatINR(data?.returns ?? 0)}
          accent="negative"
        />
        <KpiCard label="AOV" value={formatINR(data?.aov ?? 0)} />
        <KpiCard
          label="Repeat Rate"
          value={formatPct((data?.repeat_rate ?? 0) * 100)}
        />
      </div>
    </SectionBlock>
  );
}
