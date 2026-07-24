import type { ReactNode } from "react";
import { Card } from "./Card";

export function KpiCard({
  label,
  value,
  sub,
  accent,
}: {
  label: string;
  value: ReactNode;
  sub?: ReactNode;
  accent?: "teal" | "violet" | "negative";
}) {
  const accentClass =
    accent === "teal"
      ? "text-teal"
      : accent === "violet"
        ? "text-violet"
        : accent === "negative"
          ? "text-negative"
          : "text-text";
  return (
    <Card className="p-5">
      <div className="text-[11px] font-medium uppercase tracking-wider text-muted">
        {label}
      </div>
      <div className={`mt-2 text-3xl font-extrabold ${accentClass}`}>
        {value}
      </div>
      {sub != null && <div className="mt-1 text-xs text-muted">{sub}</div>}
    </Card>
  );
}
