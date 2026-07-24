import { useQuery } from "@tanstack/react-query";

export type Period = "yesterday" | "7d" | "30d" | "90d" | "all";

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`/api${path}`);
  if (!res.ok) throw new Error(`${res.status} ${res.statusText} on ${path}`);
  return res.json() as Promise<T>;
}

/** Period-scoped query hook. Keyed by path + period so switching refetches. */
export function useMetric<T>(path: string, period: Period, extra = "") {
  const sep = path.includes("?") ? "&" : "?";
  const url = `${path}${sep}period=${period}${extra}`;
  return useQuery<T>({
    queryKey: [path, period, extra],
    queryFn: () => get<T>(url),
  });
}

/** Non-period metadata (client, last-sync). */
export function useMeta<T>(path: string) {
  return useQuery<T>({ queryKey: [path], queryFn: () => get<T>(path) });
}

// ---- Response shapes ----

export interface Summary {
  gross_sales: number;
  discounts: number;
  returns: number;
  net_sales: number;
  shipping: number;
  taxes: number;
  total_sales: number;
  order_count: number;
  orders_with_returns: number;
  new_customers: number;
  returning_customers: number;
  new_customer_orders: number;
  returning_customer_orders: number;
  new_customer_revenue: number;
  returning_customer_revenue: number;
  aov: number;
  repeat_rate: number;
  return_rate: number;
}

export interface BreakdownStep {
  label: string;
  value: number;
  kind: "positive" | "negative" | "subtotal" | "total";
}
export interface SalesBreakdown {
  steps: BreakdownStep[];
}

export interface SplitItem {
  label: string;
  value: number;
}
export interface Customers {
  revenue_split: SplitItem[];
  order_split: SplitItem[];
  cohort: {
    new_customers: number;
    returning_customers: number;
    repeat_rate: number;
  };
}

export interface ProductRow {
  variant_id: string;
  product_title: string | null;
  variant_title: string | null;
  sku: string | null;
  units: number;
  gross_sales: number;
  discounts: number;
  net_sales: number;
  orders: number;
}
export interface Products {
  top: ProductRow[];
  treemap: { name: string; value: number }[];
  best_sellers: ProductRow[];
  underperformers: ProductRow[];
  total_products: number;
}

export interface Variants {
  leaderboard: ProductRow[];
  top_flavours: { name: string; net_sales: number; units: number }[];
  flavour_share: { name: string; net_sales: number; units: number }[];
}

export interface GeoRow {
  name: string;
  net_sales: number;
  orders: number;
  units: number;
  customers: number;
}
export interface Geo {
  by: string;
  rows: GeoRow[];
}

export interface ProductCity {
  product: string;
  city: string;
  net_sales: number;
  units: number;
}

export interface Returns {
  returns_value: number;
  return_rate: number;
  orders_with_returns: number;
  order_count: number;
  trend: { date: string; returns: number }[];
}

export interface FunnelStage {
  label: string;
  value: number | null;
  pct: number | null;
}
export interface Funnel {
  stages: FunnelStage[];
  conversion_rate: number;
  available: boolean;
}

export interface Sessions {
  by: string;
  rows: { name: string; value: number }[];
  available: boolean;
}

export interface OrdersByHour {
  hours: { hour: number; orders: number }[];
  peak_hour: number;
  peak_orders: number;
}

export interface Insights {
  available: boolean;
  date: string | null;
  bullets: { text: string; severity: string }[];
}

export interface LastSync {
  as_of: string;
  last_success: string | null;
  last_status: string;
}

export interface Client {
  client_id: string;
  name: string;
  currency: string;
}
