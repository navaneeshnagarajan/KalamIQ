/**
 * NSE symbol formatting utilities.
 *
 * Option symbols follow the NSE convention:
 *   NIFTY28MAR26XXXXXCE  — underlying + expiry + strike (padded) + option type
 *
 * Examples:
 *   buildOptionSymbol("NIFTY", "28MAR26", 23650, "CE") => "NIFTY28MAR2623650CE"
 *   buildOptionSymbol("BANKNIFTY", "26MAR26", 51200, "PE") => "BANKNIFTY26MAR2651200PE"
 */

import type { OptionType, Underlying } from "../types/market";

/** Build an NSE option symbol string */
export function buildOptionSymbol(
  underlying: string,
  expiry: string,
  strike: number,
  optionType: OptionType,
): string {
  return `${underlying}${expiry}${strike}${optionType}`;
}

/** Build the full exchange-prefixed symbol for WebSocket subscription */
export function buildWSSymbol(
  exchange: string,
  symbol: string,
): string {
  return `${exchange}:${symbol}`;
}

/** Build a spot index symbol for WebSocket */
export function buildSpotWSSymbol(underlying: string): string {
  const spotMap: Record<string, string> = {
    NIFTY: "NSE_INDEX:NIFTY",
    BANKNIFTY: "NSE_INDEX:BANKNIFTY",
    FINNIFTY: "NSE_INDEX:FINNIFTY",
    MIDCPNIFTY: "NSE_INDEX:MIDCPNIFTY",
    SENSEX: "BSE_INDEX:SENSEX",
    BANKEX: "BSE_INDEX:BANKEX",
  };
  return spotMap[underlying] ?? `NSE_INDEX:${underlying}`;
}

/** Build the spot symbol for REST API (OpenAlgo uses short names on NSE_INDEX) */
export function buildSpotSymbol(underlying: string): string {
  // OpenAlgo stores index symbols as-is: NIFTY, BANKNIFTY, FINNIFTY on NSE_INDEX
  const spotMap: Record<string, string> = {
    NIFTY: "NIFTY",
    BANKNIFTY: "BANKNIFTY",
    FINNIFTY: "FINNIFTY",
    MIDCPNIFTY: "MIDCPNIFTY",
    SENSEX: "SENSEX",
    BANKEX: "BANKEX",
  };
  return spotMap[underlying] ?? underlying;
}

/** Get the exchange for a spot symbol (OpenAlgo uses NSE_INDEX for indices) */
export function getSpotExchange(underlying: string): string {
  if (underlying === "SENSEX" || underlying === "BANKEX") return "BSE_INDEX";
  return "NSE_INDEX";
}

/** Get the exchange for an option symbol */
export function getOptionExchange(underlying: string): string {
  if (underlying === "SENSEX" || underlying === "BANKEX") return "BFO";
  return "NFO";
}

/** Parse an option symbol into its components */
export function parseOptionSymbol(symbol: string): {
  underlying: string;
  expiry: string;
  strike: number;
  optionType: OptionType;
} | null {
  // Match patterns like NIFTY28MAR2623650CE or BANKNIFTY26MAR2651200PE
  const match = symbol.match(/^([A-Z]+?)(\d{2}[A-Z]{3}\d{2})(\d+)(CE|PE)$/);
  if (!match) return null;

  const [, underlying, expiry, strikeStr, optionType] = match;
  return {
    underlying: underlying!,
    expiry: expiry!,
    strike: Number(strikeStr),
    optionType: optionType as OptionType,
  };
}

/** Get strike step size for an underlying */
export function getStrikeStep(underlying: Underlying | string): number {
  const steps: Record<string, number> = {
    NIFTY: 50,
    BANKNIFTY: 100,
    FINNIFTY: 50,
    MIDCPNIFTY: 25,
    SENSEX: 100,
    BANKEX: 100,
  };
  return steps[underlying] ?? 50;
}

/** Round a price to the nearest valid strike */
export function roundToStrike(price: number, underlying: string): number {
  const step = getStrikeStep(underlying);
  return Math.round(price / step) * step;
}

/** Get strikes around ATM (e.g., 10 strikes above and below) */
export function getStrikesAround(
  atm: number,
  underlying: string,
  count: number = 10,
): number[] {
  const step = getStrikeStep(underlying);
  const strikes: number[] = [];
  for (let i = -count; i <= count; i++) {
    strikes.push(atm + i * step);
  }
  return strikes;
}

/** Format expiry date string from Date to NSE format (e.g., "28MAR26") */
export function formatExpiry(date: Date): string {
  const months = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"];
  const day = String(date.getDate()).padStart(2, "0");
  const month = months[date.getMonth()]!;
  const year = String(date.getFullYear()).slice(-2);
  return `${day}${month}${year}`;
}

/** Parse NSE expiry string to a display label (e.g., "28MAR26" -> "28 Mar 2026") */
export function parseExpiryLabel(expiry: string): string {
  const match = expiry.match(/^(\d{2})([A-Z]{3})(\d{2})$/);
  if (!match) return expiry;
  const [, day, monthStr, yearStr] = match;
  const monthMap: Record<string, string> = {
    JAN: "Jan", FEB: "Feb", MAR: "Mar", APR: "Apr",
    MAY: "May", JUN: "Jun", JUL: "Jul", AUG: "Aug",
    SEP: "Sep", OCT: "Oct", NOV: "Nov", DEC: "Dec",
  };
  return `${day} ${monthMap[monthStr!] ?? monthStr} 20${yearStr}`;
}
