/** Chart configuration and indicator types */

import type { Time } from "lightweight-charts";

export type ChartRole = "ce" | "spot" | "pe";

export type TimeInterval = "1m" | "3m" | "5m" | "15m" | "30m" | "1h" | "1d";

export interface ChartConfig {
  role: ChartRole;
  symbol: string;
  exchange: string;
  interval: TimeInterval;
  showVolume: boolean;
  indicators: IndicatorConfig[];
}

export interface IndicatorConfig {
  type: IndicatorType;
  enabled: boolean;
  params: Record<string, number>;
  color: string;
  lineWidth: number;
}

export type IndicatorType = "vwap" | "ema" | "supertrend" | "bollingerBands";

// ─── Indicator Parameters ────────────────────────────────────────────────────

export interface EMAParams {
  period: number;
}

export interface VWAPParams {
  // VWAP has no user-configurable params (session-based)
}

export interface SupertrendParams {
  period: number;
  multiplier: number;
}

export interface BollingerBandsParams {
  period: number;
  stdDev: number;
}

// ─── Chart Data Points ──────────────────────────────────────────────────────

export interface CandlestickData {
  time: Time;
  open: number;
  high: number;
  low: number;
  close: number;
}

export interface VolumeData {
  time: Time;
  value: number;
  color: string;
}

export interface LineData {
  time: Time;
  value: number;
}

export interface HorizontalLineConfig {
  price: number;
  color: string;
  lineWidth: number;
  lineStyle: number; // 0=Solid, 1=Dotted, 2=Dashed, 3=LargeDashed
  label: string;
  axisLabelVisible: boolean;
}

// ─── Drawing Types ──────────────────────────────────────────────────────────

export interface DrawingLevel {
  id: string;
  price: number;
  color: string;
  label: string;
  type: "support" | "resistance" | "target" | "stoploss" | "orb_high" | "orb_low";
}
