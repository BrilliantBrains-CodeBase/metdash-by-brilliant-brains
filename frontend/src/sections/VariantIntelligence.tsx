import type { ColumnDef } from "@tanstack/react-table";
import {
  useMetric,
  type Period,
  type Variants,
  type ProductRow,
} from "../lib/api";
import { formatINR, formatNum } from "../lib/format";
import { SectionBlock } from "../components/ui/SectionBlock";
import { Card, CardTitle } from "../components/ui/Card";
import { HbarList } from "../components/ui/HbarList";
import { Donut } from "../components/ui/DonutCard";
import { DataTable } from "../components/ui/DataTable";

const columns: ColumnDef<ProductRow, any>[] = [
  {
    header: "Product",
    accessorFn: (r) => r.product_title ?? r.variant_id,
    id: "product",
  },
  { header: "Variant", accessorKey: "variant_title" },
  {
    header: "Units",
    accessorKey: "units",
    cell: (c) => formatNum(c.getValue<number>()),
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
];

export function VariantIntelligence({ period }: { period: Period }) {
  const { data } = useMetric<Variants>("/metrics/variants", period);
  return (
    <SectionBlock
      title="Flavour / Variant Intelligence"
      description="Variant-level performance and flavour leaderboard · based on order records (ShopifyQL has no variant breakdown), so totals may differ slightly from Shopify."
    >
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardTitle>Top Flavours by Net Sales</CardTitle>
          <HbarList
            items={(data?.top_flavours ?? []).map((f) => ({
              label: f.name,
              value: f.net_sales,
            }))}
            format={formatINR}
            color="var(--color-c3)"
          />
        </Card>
        <Card>
          <CardTitle>Flavour Share</CardTitle>
          <Donut
            data={(data?.flavour_share ?? []).map((f) => ({
              name: f.name,
              value: f.net_sales,
            }))}
            format={formatINR}
          />
        </Card>
      </div>
      <Card className="mt-4">
        <CardTitle>Variant Leaderboard</CardTitle>
        <DataTable columns={columns} data={data?.leaderboard ?? []} />
      </Card>
    </SectionBlock>
  );
}
