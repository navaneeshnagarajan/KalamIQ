/**
 * AIOverlay — renders AI predictions on TradingView Lightweight Charts.
 *
 * Overlay types:
 * 1. Predicted levels (purple dashed horizontal lines) — createPriceLine()
 * 2. Signal arrow marker (BULLISH/BEARISH at latest candle) — series markers
 * 3. Forecast band is noted here but not rendered on chart (use ForecastCard in chat)
 *    because LW Charts requires future timestamps which the backend doesn't provide yet.
 */

import { useEffect, useRef, type RefObject } from "react";
import {
  type IPriceLine,
  type ISeriesApi,
  type SeriesType,
  createSeriesMarkers,
} from "lightweight-charts";
import type { TradingChartRef } from "./trading-chart";
import type { PredictedLevel } from "@/lib/types";
import { useAIStore } from "@/stores/ai-store";

// Purple palette matching the cosmic theme
const PURPLE = "rgba(168, 85, 247, 0.85)";
const BULLISH_COLOR = "rgba(34, 197, 94, 1)";
const BEARISH_COLOR = "rgba(239, 68, 68, 1)";

interface AIOverlayProps {
  chartRef: RefObject<TradingChartRef | null>;
  symbol: string;
  timeframe?: string;
}

export function AIOverlay({
  chartRef,
  symbol,
  timeframe = "5m",
}: AIOverlayProps) {
  const {
    signal,
    forecast,
    showSignalOverlay,
    showForecastOverlay,
    showPredictedLevels,
    fetchSignal,
    fetchForecast,
  } = useAIStore();

  // Refs to track price lines so we can remove them on toggle/symbol change
  const priceLinesRef = useRef<IPriceLine[]>([]);

  // Fetch AI data when symbol/timeframe changes
  useEffect(() => {
    if (showSignalOverlay || showForecastOverlay || showPredictedLevels) {
      fetchSignal(symbol, timeframe);
    }
    if (showForecastOverlay || showPredictedLevels) {
      fetchForecast(symbol, 12, timeframe);
    }
  }, [
    symbol,
    timeframe,
    showSignalOverlay,
    showForecastOverlay,
    showPredictedLevels,
  ]);

  // Manage price lines for predicted levels
  useEffect(() => {
    const series = chartRef.current?.getSeriesApi();
    if (!series) return;

    // Remove existing price lines
    const seriesForRemove = series as ISeriesApi<SeriesType>;
    for (const line of priceLinesRef.current) {
      try {
        seriesForRemove.removePriceLine(line);
      } catch {
        // line may already be removed
      }
    }
    priceLinesRef.current = [];

    if (!showPredictedLevels) return;

    // Derive levels from forecast
    const levels: PredictedLevel[] = [];
    if (forecast) {
      if (forecast.mean.length > 0) {
        levels.push({
          price: forecast.mean[forecast.mean.length - 1],
          label: "target",
          confidence: 0.7,
          source: "chronos",
        });
      }
      if (forecast.low.length > 0) {
        levels.push({
          price: forecast.low[forecast.low.length - 1],
          label: "support",
          confidence: 0.6,
          source: "chronos",
        });
      }
      if (forecast.high.length > 0) {
        levels.push({
          price: forecast.high[forecast.high.length - 1],
          label: "resistance",
          confidence: 0.6,
          source: "chronos",
        });
      }
    }

    // Create price lines
    const seriesTyped = series as ISeriesApi<SeriesType>;
    for (const level of levels) {
      const lineColor =
        level.label === "resistance"
          ? BEARISH_COLOR
          : level.label === "support"
            ? BULLISH_COLOR
            : PURPLE;

      const line = seriesTyped.createPriceLine({
        price: level.price,
        color: lineColor,
        lineWidth: 1,
        lineStyle: 2, // Dashed
        axisLabelVisible: true,
        title: `${level.label} (${(level.confidence * 100).toFixed(0)}%)`,
      });
      priceLinesRef.current.push(line);
    }
  }, [showPredictedLevels, forecast, chartRef]);

  // Signal arrow markers
  useEffect(() => {
    const series = chartRef.current?.getSeriesApi();
    const chart = chartRef.current?.getChartApi();
    if (!series || !chart || !showSignalOverlay || !signal) return;

    const direction = signal.direction;
    if (direction === "NEUTRAL") return;

    // Use the last visible bar time
    const timeScale = chart.timeScale();
    const visibleRange = timeScale.getVisibleRange();
    if (!visibleRange) return;

    const arrowTime = visibleRange.to;
    const markersPlugin = createSeriesMarkers(
      series as ISeriesApi<SeriesType>,
      [
        {
          time: arrowTime,
          position:
            direction === "BULLISH"
              ? ("belowBar" as const)
              : ("aboveBar" as const),
          color: direction === "BULLISH" ? BULLISH_COLOR : BEARISH_COLOR,
          shape:
            direction === "BULLISH"
              ? ("arrowUp" as const)
              : ("arrowDown" as const),
          text: `AI ${direction} ${(signal.probability * 100).toFixed(0)}%`,
          size: 1,
        },
      ],
    );

    return () => {
      try {
        markersPlugin.setMarkers([]);
      } catch {
        // chart may be unmounted
      }
    };
  }, [showSignalOverlay, signal, chartRef]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      const series = chartRef.current?.getSeriesApi();
      if (!series) return;
      for (const line of priceLinesRef.current) {
        try {
          (series as ISeriesApi<SeriesType>).removePriceLine(line);
        } catch {
          // ignore
        }
      }
      priceLinesRef.current = [];
    };
  }, [chartRef]);

  // This component renders nothing to the DOM — it manages the chart imperatively
  return null;
}
