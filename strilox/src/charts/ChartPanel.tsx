/**
 * Single chart instance — renders one TradingView Lightweight Chart.
 * Used for CE, Spot, or PE panels.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import {
  createChart,
  CandlestickSeries,
  LineSeries,
  HistogramSeries,
  ColorType,
  CrosshairMode,
  LineStyle,
  type IChartApi,
  type ISeriesApi,
  type CandlestickData as LWCandlestickData,
  type Time,
} from "lightweight-charts";
import type { ChartRole } from "../types/chart";
import type { OHLCV } from "../types/market";
import { useChartStore } from "../store/chartStore";
import { useChartSync } from "../hooks/useChartSync";
import { useOpenAlgoREST } from "../hooks/useOpenAlgoREST";
import { useOpenAlgoWS } from "../hooks/useOpenAlgoWS";
import { computeVWAP } from "./indicators/vwap";
import { computeEMA } from "./indicators/ema";
import { computeSupertrend } from "./indicators/supertrend";
import { computeBollingerBands } from "./indicators/bollingerBands";
import { formatINRDecimal, formatPercent } from "../utils/formatting";

interface ChartPanelProps {
  role: ChartRole;
  symbol: string;
  exchange: string;
  label: string;
  ltp?: number;
  change?: number;
  changePercent?: number;
}

export function ChartPanel({
  role,
  symbol,
  exchange,
  label,
  ltp = 0,
  change = 0,
  changePercent = 0,
}: ChartPanelProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const candleSeriesRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const volumeSeriesRef = useRef<ISeriesApi<"Histogram"> | null>(null);
  const indicatorSeriesRefs = useRef<Map<string, ISeriesApi<"Line">>>(new Map());
  const bbUpperRef = useRef<ISeriesApi<"Line"> | null>(null);
  const bbLowerRef = useRef<ISeriesApi<"Line"> | null>(null);
  const dataRef = useRef<OHLCV[]>([]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const panelState = useChartStore((s) => s.panels[role]);
  const { setupSync } = useChartSync();
  const { fetchHistory } = useOpenAlgoREST();
  const { subscribe, unsubscribe, onTick } = useOpenAlgoWS();

  // ─── Create chart ────────────────────────────────────────────────────

  useEffect(() => {
    if (!containerRef.current) return;

    const chart = createChart(containerRef.current, {
      layout: {
        background: { type: ColorType.Solid, color: "#0a0a0f" },
        textColor: "#9e9ea8",
        fontFamily: "'JetBrains Mono', 'Fira Code', monospace",
        fontSize: 11,
      },
      grid: {
        vertLines: { color: "#1a1a25" },
        horzLines: { color: "#1a1a25" },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: {
          color: "#5a5a66",
          width: 1,
          style: LineStyle.Dashed,
          labelBackgroundColor: "#222230",
        },
        horzLine: {
          color: "#5a5a66",
          width: 1,
          style: LineStyle.Dashed,
          labelBackgroundColor: "#222230",
        },
      },
      rightPriceScale: {
        borderColor: "#1a1a25",
        scaleMargins: { top: 0.1, bottom: 0.2 },
      },
      timeScale: {
        borderColor: "#1a1a25",
        timeVisible: true,
        secondsVisible: false,
        rightOffset: 5,
      },
      handleScroll: { mouseWheel: true, pressedMouseMove: true },
      handleScale: { mouseWheel: true, pinch: true },
    });

    // Candlestick series
    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: "#00c853",
      downColor: "#ff1744",
      borderUpColor: "#00c853",
      borderDownColor: "#ff1744",
      wickUpColor: "#00c853",
      wickDownColor: "#ff1744",
    });

    // Volume series
    const volumeSeries = chart.addSeries(HistogramSeries, {
      priceFormat: { type: "volume" },
      priceScaleId: "volume",
    });
    chart.priceScale("volume").applyOptions({
      scaleMargins: { top: 0.8, bottom: 0 },
    });

    chartRef.current = chart;
    candleSeriesRef.current = candleSeries;
    volumeSeriesRef.current = volumeSeries;

    // Setup cross-chart sync
    const cleanupSync = setupSync(role, chart);

    // Resize observer
    const resizeObserver = new ResizeObserver((entries) => {
      for (const entry of entries) {
        const { width, height } = entry.contentRect;
        chart.applyOptions({ width, height });
      }
    });
    resizeObserver.observe(containerRef.current);

    return () => {
      cleanupSync();
      resizeObserver.disconnect();
      chart.remove();
      chartRef.current = null;
      candleSeriesRef.current = null;
      volumeSeriesRef.current = null;
      indicatorSeriesRefs.current.clear();
    };
  }, [role, setupSync]);

  // ─── Load historical data ───────────────────────────────────────────

  useEffect(() => {
    if (!symbol || !candleSeriesRef.current) return;

    let cancelled = false;

    async function loadData() {
      setLoading(true);
      try {
        const data = await fetchHistory(symbol, exchange, panelState.interval);
        if (cancelled || !candleSeriesRef.current) return;

        dataRef.current = data;

        const candles: LWCandlestickData[] = data.map((bar) => ({
          time: bar.time as Time,
          open: bar.open,
          high: bar.high,
          low: bar.low,
          close: bar.close,
        }));

        candleSeriesRef.current.setData(candles);

        if (volumeSeriesRef.current && panelState.showVolume) {
          volumeSeriesRef.current.setData(
            data.map((bar) => ({
              time: bar.time as Time,
              value: bar.volume,
              color: bar.close >= bar.open ? "#00c85340" : "#ff174440",
            })),
          );
        }

        // Apply indicators
        updateIndicators(data);

        // Fit content
        chartRef.current?.timeScale().fitContent();
      } catch (err) {
        console.error(`[ChartPanel:${role}] History load error:`, err);
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load data");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    loadData();
    return () => { cancelled = true; };
  }, [symbol, exchange, panelState.interval, fetchHistory, role]);

  // ─── Real-time tick updates ──────────────────────────────────────────

  useEffect(() => {
    if (!symbol) return;

    const wsSymbol = `${exchange}:${symbol}`;
    subscribe([wsSymbol], 2); // Quote mode for OHLCV

    onTick((tick) => {
      if (tick.symbol !== wsSymbol || !candleSeriesRef.current) return;

      // Update the latest candle
      const now = Math.floor(Date.now() / 1000);
      candleSeriesRef.current.update({
        time: now as Time,
        open: tick.open ?? tick.ltp,
        high: tick.high ?? tick.ltp,
        low: tick.low ?? tick.ltp,
        close: tick.ltp,
      });

      if (volumeSeriesRef.current && tick.volume != null) {
        volumeSeriesRef.current.update({
          time: now as Time,
          value: tick.volume,
          color: tick.ltp >= (tick.open ?? tick.ltp) ? "#00c85340" : "#ff174440",
        });
      }
    });

    return () => {
      unsubscribe([wsSymbol], 2);
    };
  }, [symbol, exchange, subscribe, unsubscribe, onTick]);

  // ─── Indicator computation ──────────────────────────────────────────

  const updateIndicators = useCallback(
    (data: OHLCV[]) => {
      if (!chartRef.current) return;
      const chart = chartRef.current;

      // Clear existing indicator series
      indicatorSeriesRefs.current.forEach((series) => {
        try { chart.removeSeries(series); } catch { /* already removed */ }
      });
      indicatorSeriesRefs.current.clear();
      if (bbUpperRef.current) {
        try { chart.removeSeries(bbUpperRef.current); } catch { /* */ }
        bbUpperRef.current = null;
      }
      if (bbLowerRef.current) {
        try { chart.removeSeries(bbLowerRef.current); } catch { /* */ }
        bbLowerRef.current = null;
      }

      const indicators = panelState.indicators;

      // VWAP
      if (indicators.vwap.enabled) {
        const vwapData = computeVWAP(data);
        const series = chart.addSeries(LineSeries, {
          color: indicators.vwap.color,
          lineWidth: indicators.vwap.lineWidth as 1 | 2 | 3 | 4,
          priceLineVisible: false,
          lastValueVisible: false,
        });
        series.setData(vwapData.map((d) => ({ time: d.time as Time, value: d.value })));
        indicatorSeriesRefs.current.set("vwap", series);
      }

      // EMA
      if (indicators.ema.enabled) {
        const period = indicators.ema.params.period ?? 20;
        const emaData = computeEMA(data, period);
        const series = chart.addSeries(LineSeries, {
          color: indicators.ema.color,
          lineWidth: indicators.ema.lineWidth as 1 | 2 | 3 | 4,
          priceLineVisible: false,
          lastValueVisible: false,
        });
        series.setData(emaData.map((d) => ({ time: d.time as Time, value: d.value })));
        indicatorSeriesRefs.current.set("ema", series);
      }

      // Supertrend
      if (indicators.supertrend.enabled) {
        const period = indicators.supertrend.params.period ?? 10;
        const multiplier = indicators.supertrend.params.multiplier ?? 3;
        const stData = computeSupertrend(data, period, multiplier);
        const series = chart.addSeries(LineSeries, {
          color: indicators.supertrend.color,
          lineWidth: indicators.supertrend.lineWidth as 1 | 2 | 3 | 4,
          priceLineVisible: false,
          lastValueVisible: false,
        });
        series.setData(
          stData.map((d) => ({
            time: d.time as Time,
            value: d.value,
            color: d.direction === "up" ? "#00c853" : "#ff1744",
          })),
        );
        indicatorSeriesRefs.current.set("supertrend", series);
      }

      // Bollinger Bands
      if (indicators.bollingerBands.enabled) {
        const period = indicators.bollingerBands.params.period ?? 20;
        const stdDev = indicators.bollingerBands.params.stdDev ?? 2;
        const bbData = computeBollingerBands(data, period, stdDev);

        const middleSeries = chart.addSeries(LineSeries, {
          color: indicators.bollingerBands.color,
          lineWidth: indicators.bollingerBands.lineWidth as 1 | 2 | 3 | 4,
          priceLineVisible: false,
          lastValueVisible: false,
        });
        middleSeries.setData(bbData.middle.map((d) => ({ time: d.time as Time, value: d.value })));
        indicatorSeriesRefs.current.set("bb_middle", middleSeries);

        const upperSeries = chart.addSeries(LineSeries, {
          color: indicators.bollingerBands.color,
          lineWidth: 1,
          lineStyle: LineStyle.Dashed,
          priceLineVisible: false,
          lastValueVisible: false,
        });
        upperSeries.setData(bbData.upper.map((d) => ({ time: d.time as Time, value: d.value })));
        bbUpperRef.current = upperSeries;

        const lowerSeries = chart.addSeries(LineSeries, {
          color: indicators.bollingerBands.color,
          lineWidth: 1,
          lineStyle: LineStyle.Dashed,
          priceLineVisible: false,
          lastValueVisible: false,
        });
        lowerSeries.setData(bbData.lower.map((d) => ({ time: d.time as Time, value: d.value })));
        bbLowerRef.current = lowerSeries;
      }
    },
    [panelState.indicators],
  );

  // Re-apply indicators when toggle changes
  useEffect(() => {
    if (dataRef.current.length > 0) {
      updateIndicators(dataRef.current);
    }
  }, [panelState.indicators, updateIndicators]);

  // ─── Render ─────────────────────────────────────────────────────────

  const ltpColor = change >= 0 ? "text-accent-green" : "text-accent-red";

  return (
    <div className="flex flex-col h-full bg-surface-0 border border-surface-3 rounded-lg overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between px-3 py-1.5 bg-surface-1 border-b border-surface-3">
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold text-text-primary uppercase tracking-wide">
            {label}
          </span>
          <span className="text-xs text-text-secondary font-mono">{symbol}</span>
        </div>
        <div className="flex items-center gap-3">
          {ltp > 0 && (
            <>
              <span className={`text-sm font-mono font-semibold ${ltpColor}`}>
                {formatINRDecimal(ltp)}
              </span>
              <span className={`text-xs font-mono ${ltpColor}`}>
                {formatPercent(changePercent)}
              </span>
            </>
          )}
        </div>
      </div>

      {/* Chart container */}
      <div ref={containerRef} className="flex-1 relative">
        {loading && (
          <div className="absolute inset-0 flex items-center justify-center bg-surface-0/80 z-10">
            <div className="flex items-center gap-2 text-text-secondary text-sm">
              <div className="w-4 h-4 border-2 border-accent-blue border-t-transparent rounded-full animate-spin" />
              Loading...
            </div>
          </div>
        )}
        {!loading && error && (
          <div className="absolute inset-0 flex items-center justify-center bg-surface-0/80 z-10">
            <div className="text-center px-4">
              <div className="text-xs text-accent-red font-mono mb-1">No data</div>
              <div className="text-[10px] text-text-muted max-w-[200px]">{error}</div>
              <div className="text-[10px] text-text-muted mt-1">Check broker session / master contracts</div>
            </div>
          </div>
        )}
      </div>

      {/* Indicator toggles */}
      <div className="flex items-center gap-1 px-2 py-1 bg-surface-1 border-t border-surface-3">
        {(Object.keys(panelState.indicators) as Array<keyof typeof panelState.indicators>).map(
          (ind) => (
            <button
              key={ind}
              onClick={() => useChartStore.getState().toggleIndicator(role, ind)}
              className={`px-2 py-0.5 text-[10px] font-mono rounded transition-colors ${
                panelState.indicators[ind].enabled
                  ? "bg-surface-3 text-text-primary"
                  : "text-text-muted hover:text-text-secondary"
              }`}
            >
              {ind.toUpperCase()}
            </button>
          ),
        )}
      </div>
    </div>
  );
}
