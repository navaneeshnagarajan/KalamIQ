/**
 * EMA (Exponential Moving Average) indicator.
 */

import type { OHLCV } from "../../types/market";

interface EMAPoint {
  time: number;
  value: number;
}

/** Compute EMA from OHLCV data using close prices */
export function computeEMA(data: OHLCV[], period: number): EMAPoint[] {
  if (data.length === 0 || period <= 0) return [];

  const result: EMAPoint[] = [];
  const multiplier = 2 / (period + 1);

  // Start with SMA for the first `period` bars
  let sum = 0;
  for (let i = 0; i < Math.min(period, data.length); i++) {
    sum += data[i]!.close;
  }

  if (data.length < period) return [];

  let ema = sum / period;
  result.push({ time: data[period - 1]!.time, value: round2(ema) });

  // EMA for remaining bars
  for (let i = period; i < data.length; i++) {
    ema = (data[i]!.close - ema) * multiplier + ema;
    result.push({ time: data[i]!.time, value: round2(ema) });
  }

  return result;
}

/** Compute multiple EMAs at once (e.g., 9, 21, 55) */
export function computeMultiEMA(
  data: OHLCV[],
  periods: number[],
): Map<number, EMAPoint[]> {
  const results = new Map<number, EMAPoint[]>();
  for (const period of periods) {
    results.set(period, computeEMA(data, period));
  }
  return results;
}

function round2(v: number): number {
  return Math.round(v * 100) / 100;
}
