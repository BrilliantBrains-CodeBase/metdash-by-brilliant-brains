import type { Insights } from "../../lib/api";
import { Card } from "./Card";
import { SeverityDot, type Severity } from "./StatusBadge";
import { Icon } from "./Icon";

/** Render **bold** markdown spans; everything else as plain text. */
function renderText(text: string) {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, i) =>
    part.startsWith("**") && part.endsWith("**") ? (
      <strong key={i} className="font-semibold text-text">
        {part.slice(2, -2)}
      </strong>
    ) : (
      <span key={i}>{part}</span>
    ),
  );
}

export function InsightsCard({ insights }: { insights?: Insights }) {
  return (
    <Card className="border-violet/30">
      <div className="mb-4 flex items-center gap-2">
        <Icon name="sparkles" size={18} className="text-violet" />
        <h3 className="text-base font-semibold text-text">AI Insights</h3>
        {insights?.date && (
          <span className="ml-auto text-xs text-muted">
            as of {insights.date}
          </span>
        )}
      </div>
      {insights?.available && insights.bullets.length > 0 ? (
        <ul className="flex flex-col gap-3">
          {insights.bullets.map((b, i) => (
            <li key={i} className="flex gap-3 text-sm text-muted">
              <SeverityDot severity={(b.severity as Severity) ?? "neutral"} />
              <span className="leading-relaxed">{renderText(b.text)}</span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-muted">
          No insights generated yet. They are produced automatically after the
          daily sync.
        </p>
      )}
    </Card>
  );
}
