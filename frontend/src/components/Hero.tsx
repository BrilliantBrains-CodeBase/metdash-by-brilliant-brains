import type { Period, Summary } from "../lib/api";
import { formatINR, formatNum } from "../lib/format";
import { Card } from "./ui/Card";

const PERIOD_LABEL: Record<Period, string> = {
  yesterday: "yesterday",
  "7d": "the last 7 days",
  "30d": "the last 30 days",
  "90d": "the last 90 days",
  all: "all time",
};

export function Hero({
  summary,
  period,
}: {
  summary?: Summary;
  period: Period;
}) {
  const net = summary?.net_sales ?? 0;
  const orders = summary?.order_count ?? 0;
  const aov = summary?.aov ?? 0;
  const returnRate = (summary?.return_rate ?? 0) * 100;

  return (
    <Card className="bg-gradient-to-br from-teal/10 via-surface to-surface">
      <p className="text-lg leading-relaxed text-text">
        <span className="text-3xl font-extrabold text-teal">
          {formatINR(net)}
        </span>{" "}
        net sales across{" "}
        <span className="text-3xl font-extrabold text-teal">
          {formatNum(orders)}
        </span>{" "}
        orders for {PERIOD_LABEL[period]}.
      </p>
      <p className="mt-2 text-sm text-muted">
        Shopify performance overview. Blended ROAS and ad metrics arrive when
        Meta &amp; Google Ads sources are connected.
      </p>
      <div className="mt-5 grid grid-cols-2 gap-3 md:grid-cols-4">
        <MiniKpi label="Net Sales" value={formatINR(net)} />
        <MiniKpi label="Orders" value={formatNum(orders)} />
        <MiniKpi label="AOV" value={formatINR(aov)} />
        <MiniKpi label="Return Rate" value={`${returnRate.toFixed(1)}%`} />
      </div>
    </Card>
  );
}

function MiniKpi({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl border border-border bg-bg/40 px-4 py-3">
      <div className="text-[11px] uppercase tracking-wider text-muted">
        {label}
      </div>
      <div className="mt-1 text-xl font-bold text-text">{value}</div>
    </div>
  );
}
