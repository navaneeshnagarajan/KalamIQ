/** OpenAlgo REST API request/response types */

// ─── Base ────────────────────────────────────────────────────────────────────

export interface ApiKeyBody {
  apikey: string;
}

export interface ApiResponse {
  status: "success" | "error";
  message?: string;
}

// ─── Smart Order ─────────────────────────────────────────────────────────────

export interface SmartOrderRequest extends ApiKeyBody {
  strategy: "Strilox";
  symbol: string;
  action: "BUY" | "SELL";
  exchange: string;
  pricetype: "MARKET" | "LIMIT" | "SL" | "SL-M";
  product: "MIS" | "NRML";
  quantity: string;
  position_size: string;
  price?: string;
  trigger_price?: string;
}

export interface SmartOrderResponse extends ApiResponse {
  orderid?: string;
}

// ─── Modify Order ────────────────────────────────────────────────────────────

export interface ModifyOrderRequest extends ApiKeyBody {
  strategy: "Strilox";
  orderid: string;
  symbol: string;
  action: "BUY" | "SELL";
  exchange: string;
  pricetype: "MARKET" | "LIMIT" | "SL" | "SL-M";
  product: "MIS" | "NRML";
  quantity: string;
  price?: string;
  trigger_price?: string;
}

export interface ModifyOrderResponse extends ApiResponse {
  orderid?: string;
}

// ─── Cancel Order ────────────────────────────────────────────────────────────

export interface CancelOrderRequest extends ApiKeyBody {
  strategy: "Strilox";
  orderid: string;
}

export interface CancelAllOrderRequest extends ApiKeyBody {
  strategy: "Strilox";
}

export interface CancelOrderResponse extends ApiResponse {}

// ─── Close Position ──────────────────────────────────────────────────────────

export interface ClosePositionRequest extends ApiKeyBody {
  strategy: "Strilox";
  symbol: string;
  exchange: string;
  product: "MIS" | "NRML";
}

export interface ClosePositionResponse extends ApiResponse {}

// ─── Books ───────────────────────────────────────────────────────────────────

export interface PositionBookRequest extends ApiKeyBody {
  strategy: "Strilox";
}

export interface OrderBookRequest extends ApiKeyBody {
  strategy: "Strilox";
}

export interface TradeBookRequest extends ApiKeyBody {
  strategy: "Strilox";
}

export interface FundsRequest extends ApiKeyBody {}

// ─── Market Data ─────────────────────────────────────────────────────────────

export interface QuoteRequest extends ApiKeyBody {
  symbol: string;
  exchange: string;
}

export interface QuoteResponse extends ApiResponse {
  ltp?: number;
  open?: number;
  high?: number;
  low?: number;
  close?: number;
  volume?: number;
  oi?: number;
}

export interface DepthRequest extends ApiKeyBody {
  symbol: string;
  exchange: string;
}

export interface DepthEntry {
  price: number;
  quantity: number;
  orders: number;
}

export interface DepthResponse extends ApiResponse {
  buy?: DepthEntry[];
  sell?: DepthEntry[];
  ltp?: number;
  totalbuyqty?: number;
  totalsellqty?: number;
}

// ─── History ─────────────────────────────────────────────────────────────────

export interface HistoryRequest extends ApiKeyBody {
  symbol: string;
  exchange: string;
  interval: "1m" | "3m" | "5m" | "15m" | "30m" | "1h" | "1d";
  start_date?: string;
  end_date?: string;
}

export interface HistoryBar {
  timestamp: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface HistoryResponse extends ApiResponse {
  data?: HistoryBar[];
}

// ─── Option Chain ────────────────────────────────────────────────────────────

export interface OptionChainRequest extends ApiKeyBody {
  symbol: string;
  exchange: string;
  expiry?: string;
}

export interface OptionSymbolRequest extends ApiKeyBody {
  symbol: string;
  exchange: string;
  expiry: string;
  strike: number;
  option_type: "CE" | "PE";
}

export interface OptionSymbolResponse extends ApiResponse {
  symbol?: string;
}

// ─── WebSocket ───────────────────────────────────────────────────────────────

export type WSMode = 1 | 2 | 3; // 1=LTP, 2=Quote, 3=Depth

export interface WSSubscribeMessage {
  action: "subscribe" | "unsubscribe";
  symbols: string[];
  mode: WSMode;
}

export interface WSTick {
  symbol: string;
  ltp: number;
  open?: number;
  high?: number;
  low?: number;
  close?: number;
  volume?: number;
  oi?: number;
  change?: number;
  change_percent?: number;
  timestamp?: number;
  // Depth fields (mode 3 only)
  buy_depth?: DepthEntry[];
  sell_depth?: DepthEntry[];
}

// ─── Funds ───────────────────────────────────────────────────────────────────

export interface FundsResponse extends ApiResponse {
  availablecash?: number;
  collateral?: number;
  m2munrealized?: number;
  m2mrealized?: number;
  utiliseddebits?: number;
}
