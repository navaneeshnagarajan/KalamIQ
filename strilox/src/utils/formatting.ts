/**
 * Formatting utilities for INR currency, quantities, and display values.
 */

import { CONFIG } from "../config";

/** Format number as INR with the Indian numbering system (lakhs, crores) */
export function formatINR(value: number, showSign: boolean = false): string {
  const absValue = Math.abs(value);
  const sign = value < 0 ? "-" : value > 0 && showSign ? "+" : "";

  // Indian numbering: 1,00,000 = 1 lakh; 1,00,00,000 = 1 crore
  const formatted = absValue.toLocaleString("en-IN", {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  });

  return `${sign}\u20B9${formatted}`;
}

/** Format number as INR with decimal places */
export function formatINRDecimal(value: number, decimals: number = 2, showSign: boolean = false): string {
  const absValue = Math.abs(value);
  const sign = value < 0 ? "-" : value > 0 && showSign ? "+" : "";

  const formatted = absValue.toLocaleString("en-IN", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });

  return `${sign}\u20B9${formatted}`;
}

/** Format a price value (e.g., option premium) */
export function formatPrice(price: number, decimals: number = 2): string {
  return price.toFixed(decimals);
}

/** Format percentage with sign */
export function formatPercent(value: number, decimals: number = 2): string {
  const sign = value > 0 ? "+" : "";
  return `${sign}${value.toFixed(decimals)}%`;
}

/** Format quantity as lots (e.g., "75 (1L)" for 1 lot NIFTY) */
export function formatQtyWithLots(qty: number, underlying: string): string {
  const lotSize = getLotSize(underlying);
  const lots = Math.abs(qty) / lotSize;
  const sign = qty < 0 ? "-" : "";
  return `${sign}${Math.abs(qty)} (${lots}L)`;
}

/** Get lot size for an underlying */
export function getLotSize(underlying: string): number {
  return CONFIG.LOT_SIZES[underlying] ?? 75;
}

/** Convert lots to quantity */
export function lotsToQty(lots: number, underlying: string): number {
  return lots * getLotSize(underlying);
}

/** Convert quantity to lots */
export function qtyToLots(qty: number, underlying: string): number {
  return Math.abs(qty) / getLotSize(underlying);
}

/** Round quantity to nearest lot size */
export function roundToLot(qty: number, underlying: string): number {
  const lotSize = getLotSize(underlying);
  return Math.round(qty / lotSize) * lotSize;
}

/** Format a compact P&L value with color indicator */
export function formatPnL(value: number): { text: string; color: "green" | "red" | "neutral" } {
  const text = formatINR(value, true);
  const color = value > 0 ? "green" : value < 0 ? "red" : "neutral";
  return { text, color } as const;
}

/** Format timestamp to IST time string */
export function formatTimeIST(timestamp: number | string | Date): string {
  const date = new Date(timestamp);
  return date.toLocaleTimeString("en-IN", {
    timeZone: "Asia/Kolkata",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  });
}

/** Format timestamp to IST date+time string */
export function formatDateTimeIST(timestamp: number | string | Date): string {
  const date = new Date(timestamp);
  return date.toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  });
}

/** Format large numbers compactly (e.g., 1.2L, 3.5Cr) */
export function formatCompact(value: number): string {
  const absValue = Math.abs(value);
  const sign = value < 0 ? "-" : "";

  if (absValue >= 1_00_00_000) {
    return `${sign}${(absValue / 1_00_00_000).toFixed(1)}Cr`;
  }
  if (absValue >= 1_00_000) {
    return `${sign}${(absValue / 1_00_000).toFixed(1)}L`;
  }
  if (absValue >= 1_000) {
    return `${sign}${(absValue / 1_000).toFixed(1)}K`;
  }
  return `${sign}${absValue.toFixed(0)}`;
}

/** Format OI (open interest) in compact form */
export function formatOI(oi: number): string {
  return formatCompact(oi);
}
