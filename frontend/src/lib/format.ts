/** Compact Indian-numbering currency: ₹1.16 Cr / ₹12.1L / ₹91.7K / ₹657. */
export function formatINR(value: number): string {
  const n = value ?? 0;
  const sign = n < 0 ? "-" : "";
  const abs = Math.abs(n);
  if (abs >= 1_00_00_000) return `${sign}₹${(abs / 1_00_00_000).toFixed(2)} Cr`;
  if (abs >= 1_00_000) return `${sign}₹${(abs / 1_00_000).toFixed(1)}L`;
  if (abs >= 1_000) return `${sign}₹${(abs / 1_000).toFixed(1)}K`;
  return `${sign}₹${Math.round(abs).toLocaleString("en-IN")}`;
}

/** Compact plain number: 83.2K, 1.7M, 657. */
export function formatNum(value: number): string {
  const n = value ?? 0;
  const abs = Math.abs(n);
  const sign = n < 0 ? "-" : "";
  if (abs >= 1_000_000) return `${sign}${(abs / 1_000_000).toFixed(1)}M`;
  if (abs >= 1_000) return `${sign}${(abs / 1_000).toFixed(1)}K`;
  return `${sign}${Math.round(abs).toLocaleString("en-IN")}`;
}

export function formatPct(value: number, digits = 1): string {
  return `${(value ?? 0).toFixed(digits)}%`;
}
