import type { Client, LastSync, Period } from "../lib/api";
import { PeriodSelector } from "./PeriodSelector";
import { ThemeToggle } from "./ThemeToggle";
import { Icon } from "./ui/Icon";

export function Header({
  client,
  lastSync,
  period,
  onPeriodChange,
}: {
  client?: Client;
  lastSync?: LastSync;
  period: Period;
  onPeriodChange: (p: Period) => void;
}) {
  return (
    <header className="sticky top-0 z-20 border-b border-border bg-bg/85 backdrop-blur">
      <div className="mx-auto flex max-w-[1400px] flex-wrap items-center gap-4 px-6 py-4">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-full bg-gradient-to-br from-teal to-c2 text-bg">
            <Icon name="chart" size={20} />
          </div>
          <div>
            <div className="text-lg font-semibold text-text">
              {client?.name ?? "Performance"}
            </div>
            <div className="text-xs text-muted">
              Executive Business Intelligence
            </div>
          </div>
        </div>

        <div className="ml-auto flex max-w-full flex-wrap items-center gap-3">
          {lastSync && (
            <span className="inline-flex items-center gap-2 rounded-full border border-border bg-surface px-3 py-1.5 text-xs text-muted">
              <span className="h-2 w-2 rounded-full bg-teal" />
              Data as of {lastSync.as_of}
            </span>
          )}
          <PeriodSelector value={period} onChange={onPeriodChange} />
          <ThemeToggle />
        </div>
      </div>
    </header>
  );
}
