/**
 * Horizontal line drawing utility for TradingView Lightweight Charts.
 * Used for support/resistance levels, SL, targets, ORB range markers.
 */

import type { IChartApi, ISeriesApi, CreatePriceLineOptions } from "lightweight-charts";
import type { DrawingLevel } from "../../types/chart";

/** Internal tracking of price lines */
const priceLines = new Map<string, { series: ISeriesApi<"Candlestick"> | ISeriesApi<"Line">; lineId: string }>();

/** Line style mapping */
const LINE_STYLES: Record<string, number> = {
  solid: 0,
  dotted: 1,
  dashed: 2,
  largeDashed: 3,
};

/** Add a horizontal price line to a chart series */
export function addHorizontalLine(
  series: ISeriesApi<"Candlestick"> | ISeriesApi<"Line">,
  level: DrawingLevel,
): void {
  const lineOptions: CreatePriceLineOptions = {
    price: level.price,
    color: level.color,
    lineWidth: getLineWidth(level.type),
    lineStyle: getLineStyle(level.type),
    axisLabelVisible: true,
    title: level.label,
  };

  series.createPriceLine(lineOptions);
  priceLines.set(level.id, { series, lineId: level.id });
}

/** Remove a horizontal price line */
export function removeHorizontalLine(
  series: ISeriesApi<"Candlestick"> | ISeriesApi<"Line">,
  level: DrawingLevel,
): void {
  // Lightweight Charts doesn't have a direct removePriceLine by ID,
  // so we recreate the price line options to find and remove it
  const lineOptions: CreatePriceLineOptions = {
    price: level.price,
    color: level.color,
    lineWidth: getLineWidth(level.type),
    lineStyle: getLineStyle(level.type),
    axisLabelVisible: true,
    title: level.label,
  };

  // Create the line object to get a reference, then remove it
  const priceLine = series.createPriceLine(lineOptions);
  series.removePriceLine(priceLine);
  priceLines.delete(level.id);
}

/** Create common drawing levels */
export function createSupportLevel(price: number, label?: string): DrawingLevel {
  return {
    id: `support_${price}_${Date.now()}`,
    price,
    color: "#00c853",
    label: label ?? `S ${price}`,
    type: "support",
  };
}

export function createResistanceLevel(price: number, label?: string): DrawingLevel {
  return {
    id: `resistance_${price}_${Date.now()}`,
    price,
    color: "#ff1744",
    label: label ?? `R ${price}`,
    type: "resistance",
  };
}

export function createTargetLevel(price: number, label?: string): DrawingLevel {
  return {
    id: `target_${price}_${Date.now()}`,
    price,
    color: "#00c853",
    label: label ?? `TGT ${price}`,
    type: "target",
  };
}

export function createStopLossLevel(price: number, label?: string): DrawingLevel {
  return {
    id: `sl_${price}_${Date.now()}`,
    price,
    color: "#ff1744",
    label: label ?? `SL ${price}`,
    type: "stoploss",
  };
}

export function createORBLevels(
  orbHigh: number,
  orbLow: number,
): [DrawingLevel, DrawingLevel] {
  return [
    {
      id: `orb_high_${Date.now()}`,
      price: orbHigh,
      color: "#2979ff",
      label: `ORB H ${orbHigh}`,
      type: "orb_high",
    },
    {
      id: `orb_low_${Date.now()}`,
      price: orbLow,
      color: "#ff9100",
      label: `ORB L ${orbLow}`,
      type: "orb_low",
    },
  ];
}

function getLineWidth(type: DrawingLevel["type"]): 1 | 2 | 3 | 4 {
  switch (type) {
    case "stoploss":
    case "target":
      return 2;
    case "orb_high":
    case "orb_low":
      return 2;
    default:
      return 1;
  }
}

function getLineStyle(type: DrawingLevel["type"]): number {
  switch (type) {
    case "support":
    case "resistance":
      return LINE_STYLES.dashed!;
    case "orb_high":
    case "orb_low":
      return LINE_STYLES.dotted!;
    case "stoploss":
      return LINE_STYLES.solid!;
    case "target":
      return LINE_STYLES.solid!;
    default:
      return LINE_STYLES.dashed!;
  }
}
