import { useState } from "react";
import { useMeta, type Client, type LastSync, type Period, type Summary, useMetric } from "./lib/api";
import { Header } from "./components/Header";
import { SourceTabs } from "./components/SourceTabs";
import { Hero } from "./components/Hero";
import { ExecutiveOverview } from "./sections/ExecutiveOverview";
import {
  SalesReconciliation,
  CustomerIntelligence,
} from "./sections/SalesAndCustomers";
import { ProductIntelligence } from "./sections/ProductIntelligence";
import { VariantIntelligence } from "./sections/VariantIntelligence";
import { GeographicIntelligence } from "./sections/GeographicIntelligence";
import { SessionsFunnel } from "./sections/SessionsFunnel";
import {
  ReturnsDashboard,
  OrdersByHourChart,
  AiInsights,
} from "./sections/ReturnsAndActivity";

export default function App() {
  const [period, setPeriod] = useState<Period>("30d");
  const { data: client } = useMeta<Client>("/meta/client");
  const { data: lastSync } = useMeta<LastSync>("/meta/last-sync");
  const { data: summary } = useMetric<Summary>("/metrics/summary", period);

  return (
    <div className="min-h-screen">
      <Header
        client={client}
        lastSync={lastSync}
        period={period}
        onPeriodChange={setPeriod}
      />
      <main className="mx-auto max-w-[1400px] px-6 py-6">
        <div className="mb-6">
          <Hero summary={summary} period={period} />
        </div>
        <div className="mb-8">
          <SourceTabs active="shopify" />
        </div>

        <ExecutiveOverview period={period} />
        <AiInsights />
        <SalesReconciliation period={period} />
        <CustomerIntelligence period={period} />
        <ProductIntelligence period={period} />
        <VariantIntelligence period={period} />
        <GeographicIntelligence period={period} />
        <SessionsFunnel period={period} />
        <ReturnsDashboard period={period} />
        <OrdersByHourChart period={period} />

        <footer className="mt-12 border-t border-border pt-6 text-center text-xs text-muted">
          Built from Shopify data · {client?.name ?? ""} · Data as of{" "}
          {lastSync?.as_of ?? "—"}
        </footer>
      </main>
    </div>
  );
}
