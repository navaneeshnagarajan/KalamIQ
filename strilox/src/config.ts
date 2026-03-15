/** Strilox configuration — all values from .env with sensible defaults */

export const CONFIG = {
  /** OpenAlgo REST API base URL (empty = use Vite proxy, avoids CORS) */
  OPENALGO_URL: import.meta.env.VITE_OPENALGO_URL ?? "",

  /** OpenAlgo API key (set in .env, never commit) */
  OPENALGO_API_KEY: import.meta.env.VITE_OPENALGO_API_KEY ?? "",

  /** OpenAlgo WebSocket URL (derived from REST URL or current origin) */
  get OPENALGO_WS_URL(): string {
    const base = this.OPENALGO_URL || window.location.origin;
    const url = new URL(base);
    const protocol = url.protocol === "https:" ? "wss:" : "ws:";
    return `${protocol}//${url.host}/ws`;
  },

  /** Default exchange for options */
  DEFAULT_EXCHANGE: (import.meta.env.VITE_DEFAULT_EXCHANGE ?? "NFO") as string,

  /** Default underlying index */
  DEFAULT_UNDERLYING: (import.meta.env.VITE_DEFAULT_UNDERLYING ?? "NIFTY") as string,

  /** Default order quantity (1 lot NIFTY = 75) */
  DEFAULT_QTY: Number(import.meta.env.VITE_DEFAULT_QTY ?? 75),

  /** Maximum allowed quantity per order */
  MAX_QTY: Number(import.meta.env.VITE_MAX_QTY ?? 750),

  /** Daily loss limit in INR — trading auto-disables beyond this */
  DAILY_LOSS_LIMIT: Number(import.meta.env.VITE_DAILY_LOSS_LIMIT ?? 5000),

  /** Market hours IST (24h format) */
  MARKET_OPEN_HOUR: 9,
  MARKET_OPEN_MINUTE: 15,
  MARKET_CLOSE_HOUR: 15,
  MARKET_CLOSE_MINUTE: 30,

  /** Polling intervals in ms */
  POLL_POSITIONS: 2000,
  POLL_ORDERS: 5000,
  POLL_TRADES: 10000,
  POLL_FUNDS: 30000,
  POLL_OPTION_CHAIN: 3000,

  /** Strategy tag for all Strilox orders */
  STRATEGY_TAG: "Strilox" as const,

  /** Lot sizes for common indices */
  LOT_SIZES: {
    NIFTY: 75,
    BANKNIFTY: 15,
    FINNIFTY: 25,
    MIDCPNIFTY: 50,
    SENSEX: 10,
    BANKEX: 15,
  } as Record<string, number>,
} as const;

/** Check if current time is within market hours (IST) */
export function isMarketOpen(): boolean {
  const now = new Date();
  // Convert to IST (UTC+5:30)
  const istOffset = 5.5 * 60 * 60 * 1000;
  const utcOffset = now.getTimezoneOffset() * 60 * 1000;
  const ist = new Date(now.getTime() + utcOffset + istOffset);

  const hours = ist.getHours();
  const minutes = ist.getMinutes();
  const totalMinutes = hours * 60 + minutes;
  const openMinutes = CONFIG.MARKET_OPEN_HOUR * 60 + CONFIG.MARKET_OPEN_MINUTE;
  const closeMinutes = CONFIG.MARKET_CLOSE_HOUR * 60 + CONFIG.MARKET_CLOSE_MINUTE;

  return totalMinutes >= openMinutes && totalMinutes <= closeMinutes;
}

/** Get the IST Date object */
export function getISTDate(): Date {
  const now = new Date();
  const istOffset = 5.5 * 60 * 60 * 1000;
  const utcOffset = now.getTimezoneOffset() * 60 * 1000;
  return new Date(now.getTime() + utcOffset + istOffset);
}
