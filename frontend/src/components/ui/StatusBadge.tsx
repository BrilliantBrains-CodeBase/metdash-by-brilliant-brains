import { cn } from "../../lib/cn";

export type Severity = "positive" | "warning" | "critical" | "neutral";

const styles: Record<Severity, string> = {
  positive: "bg-teal/15 text-teal",
  warning: "bg-amber/15 text-amber",
  critical: "bg-negative/15 text-negative",
  neutral: "bg-surface-2 text-muted",
};

export function StatusBadge({
  severity,
  children,
}: {
  severity: Severity;
  children: React.ReactNode;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold uppercase tracking-wide",
        styles[severity],
      )}
    >
      {children}
    </span>
  );
}

export function SeverityDot({ severity }: { severity: Severity }) {
  const color =
    severity === "positive"
      ? "var(--color-teal)"
      : severity === "warning"
        ? "var(--color-amber)"
        : severity === "critical"
          ? "var(--color-negative)"
          : "var(--color-muted)";
  return (
    <span
      className="mt-1.5 inline-block h-2 w-2 shrink-0 rounded-full"
      style={{ backgroundColor: color }}
    />
  );
}
