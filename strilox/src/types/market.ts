/** Market data types */

export interface OHLCV {
  time: number; // Unix timestamp (seconds)
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface Quote {
  symbol: string;
  exchange: string;
  ltp: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  oi: number;
  change: number;
  changePercent: number;
  timestamp: number;
}

export interface DepthLevel {
  price: number;
  quantity: number;
  orders: number;
}

export interface MarketDepth {
  symbol: string;
  buy: DepthLevel[];
  sell: DepthLevel[];
  totalBuyQty: number;
  totalSellQty: number;
  ltp: number;
}

export interface OptionStrike {
  strike: number;
  ceSymbol: string;
  peSymbol: string;
  ceLtp: number;
  peLtp: number;
  ceOi: number;
  peOi: number;
  ceOiChange: number;
  peOiChange: number;
  ceVolume: number;
  peVolume: number;
  ceIv: number;
  peIv: number;
  // Greeks
  ceDelta: number;
  ceGamma: number;
  ceTheta: number;
  ceVega: number;
  peDelta: number;
  peGamma: number;
  peTheta: number;
  peVega: number;
}

export interface OptionChainData {
  underlying: string;
  spotPrice: number;
  expiry: string;
  strikes: OptionStrike[];
  atmStrike: number;
  totalCeOi: number;
  totalPeOi: number;
  pcr: number; // Put-Call Ratio
  timestamp: number;
}

export type Underlying = "NIFTY" | "BANKNIFTY" | "FINNIFTY" | "MIDCPNIFTY" | "SENSEX" | "BANKEX";

export interface ExpiryInfo {
  date: string; // DDMMMYY format like "28MAR26"
  label: string; // Display label like "28 Mar 2026"
  isWeekly: boolean;
  isMonthly: boolean;
}

export type OptionType = "CE" | "PE";
