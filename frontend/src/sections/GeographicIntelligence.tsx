import type { ColumnDef } from "@tanstack/react-table";
import {
  useMetric,
  type Period,
  type Geo,
  type GeoRow,
  type ProductCity,
} from "../lib/api";
import { formatINR, formatNum } from "../lib/format";
import { SectionBlock } from "../components/ui/SectionBlock";
import { Card, CardTitle } from "../components/ui/Card";
import { HbarList } from "../components/ui/HbarList";
import { DataTable } from "../components/ui/DataTable";

const geoColumns: ColumnDef<GeoRow, any>[] = [
  { header: "Location", accessorKey: "name" },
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
    header: "Orders",
    accessorKey: "orders",
    cell: (c) => formatNum(c.getValue<number>()),
  },
];

const pcColumns: ColumnDef<ProductCity, any>[] = [
  { header: "Product", accessorKey: "product" },
  { header: "City", accessorKey: "city" },
  {
    header: "Net Sales",
    accessorKey: "net_sales",
    cell: (c) => formatINR(c.getValue<number>()),
  },
  {
    header: "Units",
    accessorKey: "units",
    cell: (c) => formatNum(c.getValue<number>()),
  },
];

export function GeographicIntelligence({ period }: { period: Period }) {
  const states = useMetric<Geo>("/metrics/geo?by=state", period);
  const cities = useMetric<Geo>("/metrics/geo?by=city", period);
  const pc = useMetric<ProductCity[]>("/metrics/geo/product-city", period);

  return (
    <SectionBlock
      title="Geographic Intelligence"
      description="Where sales come from — by state and city — and the top product × city combinations."
    >
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardTitle>Top States by Net Sales</CardTitle>
          <HbarList
            items={(states.data?.rows ?? []).slice(0, 10).map((r) => ({
              label: r.name,
              value: r.net_sales,
            }))}
            format={formatINR}
          />
        </Card>
        <Card>
          <CardTitle>Top Cities by Net Sales</CardTitle>
          <HbarList
            items={(cities.data?.rows ?? []).slice(0, 10).map((r) => ({
              label: r.name,
              value: r.net_sales,
            }))}
            format={formatINR}
            color="var(--color-c2)"
          />
        </Card>
      </div>

      <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardTitle>State Performance</CardTitle>
          <DataTable columns={geoColumns} data={states.data?.rows ?? []} />
        </Card>
        <Card>
          <CardTitle>City Performance</CardTitle>
          <DataTable columns={geoColumns} data={cities.data?.rows ?? []} />
        </Card>
      </div>

      <Card className="mt-4">
        <CardTitle>Top Product × City Combinations</CardTitle>
        <p className="mb-3 text-xs text-muted">
          Based on order records (not available in ShopifyQL).
        </p>
        <DataTable columns={pcColumns} data={pc.data ?? []} />
      </Card>
    </SectionBlock>
  );
}
