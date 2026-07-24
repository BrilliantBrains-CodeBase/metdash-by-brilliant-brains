import { cn } from "../lib/cn";
import { Icon } from "./ui/Icon";

/** Data-source pill tabs. Phase 1: Shopify active; the rest are future-scope
 *  placeholders so the multi-source shell exists from day one. */
const TABS = [
  { id: "shopify", label: "Shopify", icon: "shopping-bag", enabled: true },
  { id: "meta", label: "Meta Ads", icon: "megaphone", enabled: false },
  { id: "google", label: "Google Ads", icon: "search", enabled: false },
  { id: "whatsapp", label: "WhatsApp", icon: "message", enabled: false },
  { id: "ga4", label: "GA4", icon: "trending", enabled: false },
  { id: "cross", label: "Cross-Platform", icon: "link", enabled: false },
];

export function SourceTabs({ active = "shopify" }: { active?: string }) {
  return (
    <div className="flex flex-wrap gap-2">
      {TABS.map((tab) => (
        <button
          key={tab.id}
          disabled={!tab.enabled}
          title={tab.enabled ? undefined : "Coming in a future phase"}
          className={cn(
            "inline-flex items-center gap-2 rounded-full border px-4 py-2 text-sm font-medium transition-colors",
            active === tab.id
              ? "border-teal bg-teal text-bg"
              : tab.enabled
                ? "border-border bg-surface text-text hover:bg-surface-2"
                : "cursor-not-allowed border-border bg-surface/50 text-muted opacity-60",
          )}
        >
          <Icon name={tab.icon} size={16} />
          {tab.label}
        </button>
      ))}
    </div>
  );
}
