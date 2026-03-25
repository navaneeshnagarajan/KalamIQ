// ============================================================
// KalamIQ Nova — Shared TypeScript Types
// Used across frontend components, API client, stores, and hooks
// ============================================================

// --------------- Auth ---------------

export interface User {
  id: number;
  email: string;
  createdAt?: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  email: string;
  password: string;
}

// --------------- Market Data ---------------

export interface Quote {
  symbol: string;
  ltp: number;
  open: number;
  high: number;
  low: number;
  close: number;
  change: number;
  changePercent: number;
  volume: number;
  oi: number;
  timestamp: string;
}

export interface Tick {
  symbol: string;
  ltp: number;
  change: number;
  changePercent: number;
  timestamp: string;
}

export interface OHLCV {
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

// --------------- Trading ---------------

export type OrderSide = "BUY" | "SELL";
export type OrderType = "MARKET" | "LIMIT" | "SL" | "SL-M";
export type OrderStatus =
  | "PENDING"
  | "OPEN"
  | "COMPLETE"
  | "CANCELLED"
  | "REJECTED";

export interface Order {
  orderId: string;
  symbol: string;
  exchange: string;
  side: OrderSide;
  quantity: number;
  price: number;
  triggerPrice?: number;
  orderType: OrderType;
  productType: string;
  status: OrderStatus;
  filledQuantity?: number;
  avgPrice?: number;
  timestamp: string;
  remarks?: string;
}

export interface Position {
  symbol: string;
  exchange: string;
  productType: string;
  side: OrderSide;
  quantity: number;
  avgPrice: number;
  ltp: number;
  pnl: number;
  pnlPercent: number;
  dayPnl?: number;
  realizedPnl?: number;
  unrealizedPnl?: number;
}

export interface Fund {
  availableMargin: number;
  usedMargin: number;
  totalMargin: number;
  realizedPnl: number;
  unrealizedPnl: number;
}

// --------------- Greeks ---------------

export interface Greeks {
  delta: number;
  gamma: number;
  theta: number;
  vega: number;
  rho?: number;
  iv: number;
  theoreticalPrice?: number;
}

export interface OptionChainRow {
  strikePrice: number;
  expiry: string;
  ce: {
    ltp: number;
    oi: number;
    oiChange: number;
    volume: number;
    iv: number;
    greeks: Greeks;
  };
  pe: {
    ltp: number;
    oi: number;
    oiChange: number;
    volume: number;
    iv: number;
    greeks: Greeks;
  };
}

export interface OptionChain {
  underlying: string;
  underlyingLtp: number;
  expiry: string;
  atmStrike: number;
  rows: OptionChainRow[];
  timestamp: string;
}

// --------------- Strategies ---------------

export type StrategyStatus = "idle" | "running" | "armed" | "paused" | "error";
export type TradingMode = "full_auto" | "semi_auto" | "manual";

export interface Strategy {
  id: string;
  name: string;
  displayName: string;
  status: StrategyStatus;
  mode: TradingMode;
  pnl: number;
  trades: number;
  maxLoss?: number;
  maxProfit?: number;
  startedAt?: string;
  stoppedAt?: string;
  lastSignal?: string;
  config?: Record<string, unknown>;
}

export interface StrategySignal {
  id: string;
  strategyId: string;
  action: "ENTRY" | "EXIT" | "ADJUST" | "HOLD";
  symbol: string;
  side: OrderSide;
  quantity: number;
  confidence: number;
  reasoning: string;
  timestamp: string;
  approved?: boolean | null;
}

// --------------- Chat / AI ---------------

export type MessageRole = "user" | "assistant" | "system";

export interface ToolCall {
  id: string;
  name: string;
  args: Record<string, unknown>;
  result?: unknown;
  /** Name of the React component to render inline */
  component?: string;
  /** Props to pass to the inline component */
  props?: Record<string, unknown>;
  status?: "pending" | "running" | "complete" | "error";
}

export interface ChatMessage {
  id: string;
  role: MessageRole;
  content: string;
  toolCalls?: ToolCall[];
  metadata?: {
    model: string;
    provider?: "claude" | "lmstudio" | "openclaw";
    confidence?: number;
    reasoning?: string;
    tokensUsed?: number;
    latencyMs?: number;
  };
  timestamp: string;
  isStreaming?: boolean;
}

export interface ChatSession {
  id: string;
  title?: string;
  messages: ChatMessage[];
  createdAt: string;
  updatedAt: string;
}

// --------------- Backtest ---------------

export interface BacktestRequest {
  strategyId: string;
  symbol: string;
  fromDate: string;
  toDate: string;
  config?: Record<string, unknown>;
}

export type BacktestStatus = "queued" | "running" | "complete" | "failed";

export interface BacktestResult {
  id: string;
  strategyId: string;
  status: BacktestStatus;
  metrics?: {
    totalPnl: number;
    winRate: number;
    sharpeRatio: number;
    maxDrawdown: number;
    totalTrades: number;
    profitFactor: number;
    avgTradeReturn: number;
    annualizedReturn: number;
  };
  equityCurve?: Array<{ date: string; equity: number }>;
  trades?: Order[];
  error?: string;
  startedAt?: string;
  completedAt?: string;
}

// --------------- Analytics ---------------

export interface ScreenerSignal {
  symbol: string;
  signalType: "OI_SPURT" | "PCR_EXTREME" | "IV_RANK_HIGH" | "IV_RANK_LOW";
  value: number;
  changePercent?: number;
  strength: "weak" | "moderate" | "strong";
  timestamp: string;
}

export interface MarketRegime {
  regime: "trending_up" | "trending_down" | "rangebound" | "volatile";
  vix: number;
  adx: number;
  pcr: number;
  confidence: number;
  suggested_strategies: string[];
  timestamp: string;
}

export interface IVSurfacePoint {
  strike: number;
  expiry: string;
  iv: number;
  optionType: "CE" | "PE";
}

// --------------- API Responses ---------------

export interface ApiError {
  detail: string;
  status?: number;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  pageSize: number;
  hasMore: boolean;
}

// --------------- Settings ---------------

export interface UserSettings {
  defaultSymbol: string;
  defaultTimeframe: string;
  riskPerTrade: number;
  maxDailyLoss: number;
  notifications: {
    telegram: boolean;
    browser: boolean;
    sound: boolean;
  };
  llmProvider: "claude" | "lmstudio" | "openclaw" | "auto";
}
