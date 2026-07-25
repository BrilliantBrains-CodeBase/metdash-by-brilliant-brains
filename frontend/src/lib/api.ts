import { useQuery } from "@tanstack/react-query";

export type Period = "yesterday" | "7d" | "30d" | "90d" | "all";

/** Raised on a 401 so callers/react-query can distinguish auth failures. */
export class UnauthorizedError extends Error {
  constructor() {
    super("Unauthorized");
    this.name = "UnauthorizedError";
  }
}

// The selected brand is threaded into every metric request. BrandProvider keeps
// this in sync so the metric hooks don't each need the brand passed explicitly;
// it's also part of the query key (see useMetric) so switching brands refetches.
let currentBrand: string | null = null;
export function setApiBrand(brand: string | null) {
  currentBrand = brand;
}

// AuthProvider registers a handler here; a 401 from any request clears auth
// state + the query cache and bounces to /login.
let onUnauthorized: (() => void) | null = null;
export function setUnauthorizedHandler(fn: (() => void) | null) {
  onUnauthorized = fn;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api${path}`, { credentials: "include", ...init });
  if (res.status === 401) {
    onUnauthorized?.();
    throw new UnauthorizedError();
  }
  if (!res.ok) {
    let message = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      if (body?.detail) message = body.detail;
    } catch {
      /* non-JSON error body */
    }
    throw new Error(message);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export function get<T>(path: string): Promise<T> {
  return request<T>(path);
}

/** JSON mutation helper (POST/PATCH/DELETE). */
export function mutate<T>(
  path: string,
  method: "POST" | "PATCH" | "DELETE",
  body?: unknown,
): Promise<T> {
  return request<T>(path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
}

/** Period-scoped query hook. Keyed by path + period + brand so switching any
 *  of them refetches. */
export function useMetric<T>(path: string, period: Period, extra = "") {
  const brand = currentBrand;
  const sep = path.includes("?") ? "&" : "?";
  const brandParam = brand ? `&brand=${encodeURIComponent(brand)}` : "";
  const url = `${path}${sep}period=${period}${brandParam}${extra}`;
  return useQuery<T>({
    queryKey: [path, period, brand, extra],
    queryFn: () => get<T>(url),
  });
}

/** Brand-scoped metadata (client, last-sync) — no period, but brand-keyed. */
export function useMeta<T>(path: string) {
  const brand = currentBrand;
  const sep = path.includes("?") ? "&" : "?";
  const brandParam = brand ? `${sep}brand=${encodeURIComponent(brand)}` : "";
  return useQuery<T>({
    queryKey: [path, brand],
    queryFn: () => get<T>(`${path}${brandParam}`),
  });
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

// ---- Auth / RBAC shapes ----

// Role keys are now open-ended (built-in + custom), so this is a string, not a
// closed union. The built-in keys are still referenced by name in a few places.
export type Role = string;

export interface Me {
  user_id: string;
  email: string;
  name: string;
  role: Role;
  role_name: string;
  role_rank: number;
  brand_ids: string[] | null; // null = all brands
  permissions: string[];
  must_change_password: boolean;
  impersonated_by: string | null;
}

export interface RoleDef {
  key: string;
  name: string;
  rank: number;
  permissions: string[];
  all_brands: boolean;
  system: boolean;
  user_count: number;
}

export interface PermissionInfo {
  key: string;
  label: string;
  group: string;
}

export interface Brand {
  client_id: string;
  name: string;
  currency: string;
  timezone: string;
  status: string;
  sources: string[];
}

export interface UserRow {
  id: string;
  email: string;
  name: string;
  role: Role;
  brand_ids: string[] | null;
  status: string;
  must_change_password: boolean;
  last_login_at: string | null;
  created_at: string | null;
}

export interface Invitation {
  id: string;
  email: string;
  role: Role;
  brand_ids: string[] | null;
  expires_at: string | null;
  created_at: string | null;
}

export interface AuditEntry {
  _id: string;
  at: string;
  action: string;
  actor_email: string | null;
  actor_role: string | null;
  target_type: string | null;
  target_id: string | null;
  brand_id: string | null;
  ip: string | null;
  meta: Record<string, unknown>;
}
