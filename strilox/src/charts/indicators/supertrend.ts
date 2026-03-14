/**
 * Supertrend indicator.
 * Based on ATR (Average True Range) with a configurable multiplier.
 */

import type { OHLCV } from "../../types/market";

interface SupertrendPoint {
  time: number;
  value: number;
  direction: "up" | "down"; // "up" = bullish (green), "down" = bearish (red)
}

/** Compute Supertrend from OHLCV data */
export function computeSupertrend(
  data: OHLCV[],
  period: number = 10,
  multiplier: number = 3,
): SupertrendPoint[] {
  if (data.length < period + 1) return [];

  // Step 1: Compute True Range and ATR
  const tr: number[] = [];
  for (let i = 0; i < data.length; i++) {
    if (i === 0) {
      tr.push(data[i]!.high - data[i]!.low);
    } else {
      const high = data[i]!.high;
      const low = data[i]!.low;
      const prevClose = data[i - 1]!.close;
      tr.push(Math.max(high - low, Math.abs(high - prevClose), Math.abs(low - prevClose)));
    }
  }

  // ATR using RMA (Wilder's smoothing)
  const atr: number[] = new Array(data.length).fill(0);
  let atrSum = 0;
  for (let i = 0; i < period; i++) {
    atrSum += tr[i]!;
  }
  atr[period - 1] = atrSum / period;

  for (let i = period; i < data.length; i++) {
    atr[i] = (atr[i - 1]! * (period - 1) + tr[i]!) / period;
  }

  // Step 2: Compute Supertrend
  const result: SupertrendPoint[] = [];
  let upperBand = 0;
  let lowerBand = 0;
  let prevUpperBand = 0;
  let prevLowerBand = 0;
  let supertrend = 0;
  let prevSupertrend = 0;
  let direction: "up" | "down" = "up";

  for (let i = period - 1; i < data.length; i++) {
    const hl2 = (data[i]!.high + data[i]!.low) / 2;
    const atrVal = atr[i]!;

    const basicUpperBand = hl2 + multiplier * atrVal;
    const basicLowerBand = hl2 - multiplier * atrVal;

    if (i === period - 1) {
      upperBand = basicUpperBand;
      lowerBand = basicLowerBand;
      supertrend = data[i]!.close > upperBand ? lowerBand : upperBand;
      direction = data[i]!.close > upperBand ? "up" : "down";
    } else {
      // Upper band: take min of current basic upper band and previous upper band
      // (only if previous close was above previous upper band)
      upperBand =
        basicUpperBand < prevUpperBand || data[i - 1]!.close > prevUpperBand
          ? basicUpperBand
          : prevUpperBand;

      // Lower band: take max of current basic lower band and previous lower band
      // (only if previous close was below previous lower band)
      lowerBand =
        basicLowerBand > prevLowerBand || data[i - 1]!.close < prevLowerBand
          ? basicLowerBand
          : prevLowerBand;

      // Determine supertrend direction
      if (prevSupertrend === prevUpperBand) {
        // Was bearish
        if (data[i]!.close > upperBand) {
          supertrend = lowerBand;
          direction = "up";
        } else {
          supertrend = upperBand;
          direction = "down";
        }
      } else {
        // Was bullish
        if (data[i]!.close < lowerBand) {
          supertrend = upperBand;
          direction = "down";
        } else {
          supertrend = lowerBand;
          direction = "up";
        }
      }
    }

    prevUpperBand = upperBand;
    prevLowerBand = lowerBand;
    prevSupertrend = supertrend;

    result.push({
      time: data[i]!.time,
      value: round2(supertrend),
      direction,
    });
  }

  return result;
}

function round2(v: number): number {
  return Math.round(v * 100) / 100;
}
