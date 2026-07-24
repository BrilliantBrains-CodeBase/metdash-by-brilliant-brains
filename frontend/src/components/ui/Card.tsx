import type { ReactNode } from "react";
import { cn } from "../../lib/cn";

export const CHART_COLORS = [
  "var(--color-c1)",
  "var(--color-c2)",
  "var(--color-c3)",
  "var(--color-c4)",
  "var(--color-c5)",
];

export function Card({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "rounded-[var(--radius-card)] border border-border bg-surface p-6 shadow-lg shadow-black/20",
        className,
      )}
    >
      {children}
    </div>
  );
}

export function CardTitle({ children }: { children: ReactNode }) {
  return (
    <h3 className="mb-4 text-base font-semibold text-text">{children}</h3>
  );
}
