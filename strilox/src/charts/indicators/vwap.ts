/**
 * VWAP (Volume Weighted Average Price) indicator.
 * Session-based — resets at the start of each trading day.
 */

import type { OHLCV } from "../../types/market";

interface VWAPPoint {
  time: number;
  value: number;
}

/** Compute VWAP from OHLCV data. Resets daily at 9:15 IST. */
export function computeVWAP(data: OHLCV[]): VWAPPoint[] {
  if (data.length === 0) return [];

  const result: VWAPPoint[] = [];
  let cumulativeTPV = 0; // Cumulative (typical price * volume)
  let cumulativeVolume = 0;
  let currentDay = -1;

  for (const bar of data) {
    // Determine the day from the timestamp
    const date = new Date(bar.time * 1000);
    const dayOfYear = getDayOfYear(date);

    // Reset at session start (new day)
    if (dayOfYear !== currentDay) {
      cumulativeTPV = 0;
      cumulativeVolume = 0;
      currentDay = dayOfYear;
    }

    const typicalPrice = (bar.high + bar.low + bar.close) / 3;
    cumulativeTPV += typicalPrice * bar.volume;
    cumulativeVolume += bar.volume;

    const vwap = cumulativeVolume > 0 ? cumulativeTPV / cumulativeVolume : typicalPrice;

    result.push({
      time: bar.time,
      value: Math.round(vwap * 100) / 100,
    });
  }

  return result;
}

/** Compute VWAP with standard deviation bands */
export function computeVWAPBands(
  data: OHLCV[],
  stdDevMultiplier: number = 2,
): {
  vwap: VWAPPoint[];
  upper: VWAPPoint[];
  lower: VWAPPoint[];
} {
  if (data.length === 0) return { vwap: [], upper: [], lower: [] };

  const vwapPoints: VWAPPoint[] = [];
  const upperPoints: VWAPPoint[] = [];
  const lowerPoints: VWAPPoint[] = [];

  let cumulativeTPV = 0;
  let cumulativeVolume = 0;
  let cumulativeTP2V = 0; // For variance calculation
  let currentDay = -1;

  for (const bar of data) {
    const date = new Date(bar.time * 1000);
    const dayOfYear = getDayOfYear(date);

    if (dayOfYear !== currentDay) {
      cumulativeTPV = 0;
      cumulativeVolume = 0;
      cumulativeTP2V = 0;
      currentDay = dayOfYear;
    }

    const typicalPrice = (bar.high + bar.low + bar.close) / 3;
    cumulativeTPV += typicalPrice * bar.volume;
    cumulativeVolume += bar.volume;
    cumulativeTP2V += typicalPrice * typicalPrice * bar.volume;

    if (cumulativeVolume === 0) continue;

    const vwap = cumulativeTPV / cumulativeVolume;
    const variance = cumulativeTP2V / cumulativeVolume - vwap * vwap;
    const stdDev = Math.sqrt(Math.max(variance, 0));
    const band = stdDev * stdDevMultiplier;

    vwapPoints.push({ time: bar.time, value: round2(vwap) });
    upperPoints.push({ time: bar.time, value: round2(vwap + band) });
    lowerPoints.push({ time: bar.time, value: round2(vwap - band) });
  }

  return { vwap: vwapPoints, upper: upperPoints, lower: lowerPoints };
}

function getDayOfYear(date: Date): number {
  const start = new Date(date.getFullYear(), 0, 0);
  const diff = date.getTime() - start.getTime();
  return Math.floor(diff / (1000 * 60 * 60 * 24));
}

function round2(v: number): number {
  return Math.round(v * 100) / 100;
}
