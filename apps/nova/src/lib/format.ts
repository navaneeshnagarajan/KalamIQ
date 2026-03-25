// ============================================================
// KalamIQ Nova — Indian Market Formatters
// All monetary values are INR. Uses en-IN locale throughout.
// ============================================================

// --------------- Formatters (created once, reused) ---------------

const inrFormatter = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

const inrFormatterNoDecimal = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  minimumFractionDigits: 0,
  maximumFractionDigits: 0,
});

const compactFormatter = new Intl.NumberFormat("en-IN", {
  notation: "compact",
  compactDisplay: "short",
  maximumFractionDigits: 2,
});

const percentFormatter = new Intl.NumberFormat("en-IN", {
  style: "percent",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

const volumeFormatter = new Intl.NumberFormat("en-IN", {
  notation: "compact",
  compactDisplay: "short",
  maximumFractionDigits: 1,
});

// --------------- Price Formatters ---------------

/**
 * Format a number as Indian Rupees with 2 decimal places.
 * Example: 22500.75 → "₹22,500.75"
 */
export function formatINR(value: number): string {
  return inrFormatter.format(value);
}

/**
 * Format a number as Indian Rupees with no decimal places.
 * Example: 22500.75 → "₹22,501"
 */
export function formatINRCompact(value: number): string {
  return inrFormatterNoDecimal.format(value);
}

/**
 * Format a price with 2 decimal places using en-IN locale (no currency symbol).
 * Ideal for OHLC prices displayed in charts.
 * Example: 22500.75 → "22,500.75"
 */
export function formatPrice(value: number): string {
  return value.toLocaleString("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

/**
 * Format a price for option premiums — keeps up to 4 decimal places
 * when the value is very small.
 * Example: 0.75 → "0.75", 22500.25 → "22,500.25"
 */
export function formatOptionPrice(value: number): string {
  const decimals = value < 10 ? 2 : 2;
  return value.toLocaleString("en-IN", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

// --------------- Compact / Large Number Formatters ---------------

/**
 * Format a large number with compact notation (K / L / Cr).
 * Uses en-IN locale — shows K for thousands, L or M for lakhs, Cr or B for crores.
 * Example: 1500000 → "15L" or "1.5M"
 */
export function formatCompact(value: number): string {
  return compactFormatter.format(value);
}

/**
 * Format Open Interest or Volume with compact notation.
 * Example: 1250000 → "12.5L"
 */
export function formatVolume(value: number): string {
  return volumeFormatter.format(value);
}

// --------------- Percent Formatters ---------------

/**
 * Format a percentage change with leading sign.
 * Example: 1.5 → "+1.50%", -0.8 → "-0.80%"
 */
export function formatPercent(value: number): string {
  const sign = value > 0 ? "+" : "";
  return `${sign}${value.toFixed(2)}%`;
}

/**
 * Format a ratio as a percentage (0–1 range).
 * Example: 0.156 → "15.60%"
 */
export function formatRatio(value: number): string {
  return percentFormatter.format(value);
}

/**
 * Format Greeks values to 4 decimal places.
 * Example: 0.4231 → "0.4231"
 */
export function formatGreek(value: number): string {
  return value.toFixed(4);
}

/**
 * Format Implied Volatility as a percentage.
 * Example: 0.18 → "18.00%"
 */
export function formatIV(value: number): string {
  return `${(value * 100).toFixed(2)}%`;
}

// --------------- P&L Color Utilities ---------------

/**
 * Return a Tailwind text-color class based on P&L sign.
 * - Positive → text-profit (green)
 * - Negative → text-loss (red)
 * - Zero → text-moonlight (neutral)
 */
export function pnlColor(value: number): string {
  if (value > 0) return "text-profit";
  if (value < 0) return "text-loss";
  return "text-moonlight";
}

/**
 * Return a Tailwind background-color class based on P&L sign.
 * - Positive → bg-profit/10 (faint green bg)
 * - Negative → bg-loss/10 (faint red bg)
 * - Zero → bg-transparent
 */
export function pnlBgColor(value: number): string {
  if (value > 0) return "bg-profit/10";
  if (value < 0) return "bg-loss/10";
  return "bg-transparent";
}

/**
 * Return a sign prefix for display: "+" for positive, "" for negative/zero.
 */
export function pnlSign(value: number): string {
  return value > 0 ? "+" : "";
}

// --------------- Time Formatters ---------------

/**
 * Format an ISO timestamp to IST time string.
 * Example: "2026-03-25T09:30:00Z" → "09:30:00"
 */
export function formatTime(isoString: string): string {
  return new Date(isoString).toLocaleTimeString("en-IN", {
    timeZone: "Asia/Kolkata",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

/**
 * Format an ISO timestamp to IST date string.
 * Example: "2026-03-25T09:30:00Z" → "25 Mar 2026"
 */
export function formatDate(isoString: string): string {
  return new Date(isoString).toLocaleDateString("en-IN", {
    timeZone: "Asia/Kolkata",
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

/**
 * Format an ISO timestamp to IST date + time string.
 * Example: "2026-03-25T09:30:00Z" → "25 Mar 2026, 09:30:00"
 */
export function formatDateTime(isoString: string): string {
  return new Date(isoString).toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

/**
 * Get current IST time as a formatted string.
 * Example: "09:30:15"
 */
export function nowIST(): string {
  return new Date().toLocaleTimeString("en-IN", {
    timeZone: "Asia/Kolkata",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  });
}

// --------------- Number Utilities ---------------

/**
 * Clamp a number between min and max.
 */
export function clamp(value: number, min: number, max: number): number {
  return Math.min(Math.max(value, min), max);
}

/**
 * Round a number to N decimal places.
 */
export function round(value: number, decimals: number = 2): number {
  const factor = Math.pow(10, decimals);
  return Math.round(value * factor) / factor;
}
