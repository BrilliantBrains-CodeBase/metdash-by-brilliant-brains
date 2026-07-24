import type { ColumnDef } from "@tanstack/react-table";
import {
  useMetric,
  type Period,
  type Products,
  type ProductRow,
} from "../lib/api";
import { formatINR, formatNum } from "../lib/format";
import { SectionBlock } from "../components/ui/SectionBlock";
import { Card, CardTitle } from "../components/ui/Card";
import { HbarList } from "../components/ui/HbarList";
import { TreemapCard } from "../components/ui/TreemapCard";
import { DataTable } from "../components/ui/DataTable";

const columns: ColumnDef<ProductRow, any>[] = [
  {
    header: "Product",
    accessorFn: (r) => r.product_title ?? r.variant_id,
    id: "product",
    cell: (c) => <span className="text-text">{c.getValue<string>()}</span>,
  },
  {
    header: "Net Sales",
    accessorKey: "net_sales",
    cell: (c) => (
      <span className="font-semibold text-teal">
        {formatINR(c.getValue<number>())}
      </span>
    ),
  },
  {
    header: "Gross Sales",
    accessorKey: "gross_sales",
    cell: (c) => formatINR(c.getValue<number>()),
  },
  {
    header: "Orders",
    accessorKey: "orders",
    cell: (c) => formatNum(c.getValue<number>()),
  },
];

export function ProductIntelligence({ period }: { period: Period }) {
  const { data } = useMetric<Products>("/metrics/products", period);
  const { data: table } = useMetric<ProductRow[]>(
    "/metrics/products/table",
    period,
  );
  return (
    <SectionBlock
      title="Product Intelligence"
      description={`Top products, revenue contribution, and full catalog performance${
        data ? ` — ${data.total_products} SKUs sold` : ""
      }.`}
    >
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardTitle>Top 10 Products by Net Sales</CardTitle>
          <HbarList
            items={(data?.top ?? []).map((p) => ({
              label: p.product_title ?? p.variant_id,
              value: p.net_sales,
            }))}
            format={formatINR}
          />
        </Card>
        <Card>
          <CardTitle>Revenue Contribution</CardTitle>
          <TreemapCard data={data?.treemap ?? []} format={formatINR} />
        </Card>
      </div>

      <Card className="mt-4">
        <CardTitle>Full Product Performance</CardTitle>
        <DataTable columns={columns} data={table ?? []} />
      </Card>

      <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardTitle>Best Sellers</CardTitle>
          <RankList rows={data?.best_sellers ?? []} />
        </Card>
        <Card>
          <CardTitle>Underperformers (lowest net sales)</CardTitle>
          <RankList rows={data?.underperformers ?? []} negative />
        </Card>
      </div>
    </SectionBlock>
  );
}

function RankList({
  rows,
  negative,
}: {
  rows: ProductRow[];
  negative?: boolean;
}) {
  return (
    <ol className="flex flex-col gap-2">
      {rows.map((r, i) => (
        <li
          key={r.variant_id}
          className="flex items-center justify-between text-sm"
        >
          <span className="flex items-center gap-2">
            <span className="w-5 text-muted tabular-nums">{i + 1}</span>
            <span className="text-text">
              {r.product_title ?? r.variant_id}
            </span>
          </span>
          <span
            className={`tabular-nums ${negative ? "text-negative" : "text-teal"}`}
          >
            {formatINR(r.net_sales)}
          </span>
        </li>
      ))}
    </ol>
  );
}
