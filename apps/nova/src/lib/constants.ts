// ============================================================
// KalamIQ Nova — App Constants
// Symbols, timeframes, market hours, and other fixed values
// ============================================================

// --------------- Trading Symbols ---------------

export const SYMBOLS = {
  indices: ["NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX"] as const,
  popular: [
    "RELIANCE",
    "TCS",
    "HDFCBANK",
    "INFY",
    "ICICIBANK",
    "HDFC",
    "SBIN",
    "BHARTIARTL",
  ] as const,
} as const;

export type IndexSymbol = (typeof SYMBOLS.indices)[number];
export type PopularSymbol = (typeof SYMBOLS.popular)[number];

/** Full list of F&O eligible index symbols for option chain lookups */
export const FO_INDICES: ReadonlyArray<string> = [
  "NIFTY",
  "BANKNIFTY",
  "FINNIFTY",
  "MIDCPNIFTY",
  "SENSEX",
  "BANKEX",
];

// --------------- Timeframes ---------------

export const TIMEFRAMES = [
  { value: "1m", label: "1 Min", seconds: 60 },
  { value: "3m", label: "3 Min", seconds: 180 },
  { value: "5m", label: "5 Min", seconds: 300 },
  { value: "10m", label: "10 Min", seconds: 600 },
  { value: "15m", label: "15 Min", seconds: 900 },
  { value: "30m", label: "30 Min", seconds: 1800 },
  { value: "1h", label: "1 Hour", seconds: 3600 },
  { value: "4h", label: "4 Hour", seconds: 14400 },
  { value: "1d", label: "1 Day", seconds: 86400 },
  { value: "1w", label: "1 Week", seconds: 604800 },
] as const;

export type Timeframe = (typeof TIMEFRAMES)[number]["value"];

export const DEFAULT_TIMEFRAME: Timeframe = "5m";

// --------------- Market Hours (IST) ---------------

export const MARKET_HOURS = {
  /** NSE market open — 9:15 AM IST */
  open: { hour: 9, minute: 15 },
  /** NSE market close — 3:30 PM IST */
  close: { hour: 15, minute: 30 },
  /** Pre-market session start */
  preOpen: { hour: 9, minute: 0 },
  /** Post-market close */
  postClose: { hour: 15, minute: 40 },
  timezone: "Asia/Kolkata",
} as const;

// --------------- Option Symbol Format ---------------

/** NSE option symbol format: NIFTY28MAR26XXXXXCE */
export const OPTION_SYMBOL_FORMAT = "{SYMBOL}{DDMMMYY}{STRIKE}{CE|PE}";

/** Lot sizes for major indices */
export const LOT_SIZES: Record<string, number> = {
  NIFTY: 75,
  BANKNIFTY: 30,
  FINNIFTY: 65,
  MIDCPNIFTY: 120,
  SENSEX: 20,
  BANKEX: 30,
};

// --------------- API Endpoints ---------------

export const API_ENDPOINTS = {
  auth: {
    login: "/auth/login",
    register: "/auth/register",
    refresh: "/auth/refresh",
    logout: "/auth/logout",
    me: "/auth/me",
  },
  market: {
    quote: (symbol: string) => `/market/quote/${symbol}`,
    optionChain: (symbol: string, expiry: string) =>
      `/market/option-chain/${symbol}?expiry=${expiry}`,
    history: (symbol: string) => `/market/history/${symbol}`,
    indices: "/market/indices",
  },
  trading: {
    order: "/trading/order",
    positions: "/trading/positions",
    orders: "/trading/orders",
    funds: "/trading/funds",
  },
  strategies: {
    list: "/strategies",
    start: (id: string) => `/strategies/${id}/start`,
    stop: (id: string) => `/strategies/${id}/stop`,
  },
  backtest: {
    run: "/backtest/run",
    results: (id: string) => `/backtest/results/${id}`,
  },
  analytics: {
    screener: "/analytics/screener",
    regime: "/analytics/regime",
    greeks: "/analytics/greeks",
  },
  chat: "/chat",
  health: "/health",
} as const;

// --------------- UI Constants ---------------

/** Sidebar nav items — must match TanStack Router file routes */
export const NAV_ITEMS = [
  { to: "/chat", label: "Chat", icon: "MessageSquare" },
  { to: "/dashboard", label: "Dashboard", icon: "LayoutDashboard" },
  { to: "/charts", label: "Charts", icon: "LineChart" },
  { to: "/positions", label: "Positions", icon: "Briefcase" },
  { to: "/strategies", label: "Strategies", icon: "Brain" },
  { to: "/backtest", label: "Backtest", icon: "FlaskConical" },
  { to: "/analytics", label: "Analytics", icon: "BarChart3" },
  { to: "/settings", label: "Settings", icon: "Settings" },
] as const;

/** Routes that bypass the app shell (no sidebar/header) */
export const SHELL_EXEMPT_PATHS: ReadonlyArray<string> = ["/login", "/register"];

// --------------- Trading Limits ---------------

export const TRADING_LIMITS = {
  /** SEBI mandated maximum order rate */
  maxOrdersPerSecond: 10,
  /** Default max daily loss in INR */
  defaultMaxDailyLoss: 10_000,
  /** Default max risk per trade in INR */
  defaultRiskPerTrade: 2_000,
} as const;

// --------------- P&L Colors ---------------

export const PNL_THRESHOLDS = {
  /** Value below which loss color kicks in */
  lossThreshold: 0,
  /** Value above which profit color kicks in */
  profitThreshold: 0,
} as const;
