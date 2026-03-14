/**
 * Bollinger Bands indicator.
 * Middle band = SMA, upper/lower = SMA +/- (stdDev * multiplier).
 */

import type { OHLCV } from "../../types/market";

interface BandPoint {
  time: number;
  value: number;
}

interface BollingerBandsResult {
  upper: BandPoint[];
  middle: BandPoint[];
  lower: BandPoint[];
}

/** Compute Bollinger Bands from OHLCV data using close prices */
export function computeBollingerBands(
  data: OHLCV[],
  period: number = 20,
  stdDevMultiplier: number = 2,
): BollingerBandsResult {
  if (data.length < period) {
    return { upper: [], middle: [], lower: [] };
  }

  const upper: BandPoint[] = [];
  const middle: BandPoint[] = [];
  const lower: BandPoint[] = [];

  for (let i = period - 1; i < data.length; i++) {
    // Calculate SMA
    let sum = 0;
    for (let j = i - period + 1; j <= i; j++) {
      sum += data[j]!.close;
    }
    const sma = sum / period;

    // Calculate standard deviation
    let sqDiffSum = 0;
    for (let j = i - period + 1; j <= i; j++) {
      const diff = data[j]!.close - sma;
      sqDiffSum += diff * diff;
    }
    const stdDev = Math.sqrt(sqDiffSum / period);
    const band = stdDev * stdDevMultiplier;

    const time = data[i]!.time;
    middle.push({ time, value: round2(sma) });
    upper.push({ time, value: round2(sma + band) });
    lower.push({ time, value: round2(sma - band) });
  }

  return { upper, middle, lower };
}

/** Compute Bollinger Band Width (normalized) */
export function computeBandWidth(
  data: OHLCV[],
  period: number = 20,
  stdDevMultiplier: number = 2,
): BandPoint[] {
  const bands = computeBollingerBands(data, period, stdDevMultiplier);
  const result: BandPoint[] = [];

  for (let i = 0; i < bands.middle.length; i++) {
    const mid = bands.middle[i]!;
    const up = bands.upper[i]!;
    const lo = bands.lower[i]!;
    const width = mid.value > 0 ? (up.value - lo.value) / mid.value : 0;
    result.push({ time: mid.time, value: round2(width * 100) }); // as percentage
  }

  return result;
}

/** Compute %B (where price is relative to bands, 0 = lower, 1 = upper) */
export function computePercentB(
  data: OHLCV[],
  period: number = 20,
  stdDevMultiplier: number = 2,
): BandPoint[] {
  const bands = computeBollingerBands(data, period, stdDevMultiplier);
  const result: BandPoint[] = [];

  for (let i = 0; i < bands.middle.length; i++) {
    const dataIdx = i + period - 1;
    const close = data[dataIdx]!.close;
    const up = bands.upper[i]!.value;
    const lo = bands.lower[i]!.value;
    const range = up - lo;
    const pctB = range > 0 ? (close - lo) / range : 0.5;
    result.push({ time: bands.middle[i]!.time, value: round2(pctB) });
  }

  return result;
}

function round2(v: number): number {
  return Math.round(v * 100) / 100;
}
