import {
  useEffect,
  useRef,
  useImperativeHandle,
  forwardRef,
  memo,
} from "react";
import {
  createChart,
  CandlestickSeries,
  type IChartApi,
  type ISeriesApi,
  type CandlestickData,
  type Time,
  ColorType,
  CrosshairMode,
  type MouseEventParams,
} from "lightweight-charts";
import { cn } from "@/lib/cn";

export interface TradingChartProps {
  /** OHLCV candle data */
  data: CandlestickData<Time>[];
  /** Chart height */
  height?: number;
  /** Symbol label displayed top-left */
  symbol?: string;
  /** Optional className for container */
  className?: string;
  /** Crosshair move callback for sync */
  onCrosshairMove?: (params: MouseEventParams) => void;
  /** Unique ID for chart sync */
  chartId?: string;
}

export interface TradingChartRef {
  /** Direct access to the LW chart API */
  getChartApi: () => IChartApi | null;
  /** Direct access to the candlestick series */
  getSeriesApi: () => ISeriesApi<"Candlestick"> | null;
  /** Update or append a single candle */
  updateCandle: (candle: CandlestickData<Time>) => void;
}

export const TradingChart = memo(
  forwardRef<TradingChartRef, TradingChartProps>(function TradingChart(
    { data, height = 400, symbol, className, onCrosshairMove, chartId },
    ref,
  ) {
    const containerRef = useRef<HTMLDivElement>(null);
    const chartRef = useRef<IChartApi | null>(null);
    const seriesRef = useRef<ISeriesApi<"Candlestick"> | null>(null);

    // Expose imperative methods
    useImperativeHandle(ref, () => ({
      getChartApi: () => chartRef.current,
      getSeriesApi: () => seriesRef.current,
      updateCandle: (candle: CandlestickData<Time>) => {
        seriesRef.current?.update(candle);
      },
    }));

    // Create chart on mount
    useEffect(() => {
      const container = containerRef.current;
      if (!container) return;

      const chart = createChart(container, {
        width: container.clientWidth,
        height,
        layout: {
          background: { type: ColorType.Solid, color: "transparent" },
          textColor: "#94a3b8", // moonlight
          fontFamily: "'Inter', system-ui, sans-serif",
          fontSize: 11,
        },
        grid: {
          vertLines: { color: "rgba(26, 26, 46, 0.5)" },
          horzLines: { color: "rgba(26, 26, 46, 0.5)" },
        },
        crosshair: {
          mode: CrosshairMode.Normal,
          vertLine: { color: "rgba(168, 85, 247, 0.4)", width: 1, style: 2 },
          horzLine: { color: "rgba(168, 85, 247, 0.4)", width: 1, style: 2 },
        },
        rightPriceScale: {
          borderColor: "rgba(26, 26, 46, 0.5)",
        },
        timeScale: {
          borderColor: "rgba(26, 26, 46, 0.5)",
          timeVisible: true,
          secondsVisible: false,
        },
      });

      // v5 API: use addSeries with CandlestickSeries definition
      const series = chart.addSeries(CandlestickSeries, {
        upColor: "#22c55e",
        downColor: "#ef4444",
        borderUpColor: "#22c55e",
        borderDownColor: "#ef4444",
        wickUpColor: "#22c55e",
        wickDownColor: "#ef4444",
      });

      if (data.length > 0) {
        series.setData(data);
        chart.timeScale().fitContent();
      }

      chartRef.current = chart;
      seriesRef.current = series;

      // Crosshair sync
      if (onCrosshairMove && chartId) {
        chart.subscribeCrosshairMove((param) => {
          onCrosshairMove(param);
        });
      }

      // Resize observer
      const resizeObserver = new ResizeObserver((entries) => {
        const { width: w, height: h } = entries[0].contentRect;
        chart.applyOptions({ width: w, height: h || height });
      });
      resizeObserver.observe(container);

      return () => {
        resizeObserver.disconnect();
        chart.remove();
        chartRef.current = null;
        seriesRef.current = null;
      };
      // eslint-disable-next-line react-hooks/exhaustive-deps
    }, []);

    // Update data when it changes (new symbol/timeframe)
    useEffect(() => {
      if (seriesRef.current && data.length > 0) {
        seriesRef.current.setData(data);
        chartRef.current?.timeScale().fitContent();
      }
    }, [data]);

    return (
      <div
        className={cn("relative w-full", className)}
        role="img"
        aria-label={`${symbol ?? "Trading"} candlestick chart${data.length > 0 ? `, ${data.length} candles` : ""}`}
      >
        {symbol && (
          <div className="absolute top-2 left-3 z-10 text-xs font-mono text-moonlight/60">
            {symbol}
          </div>
        )}
        <span className="sr-only">
          {symbol ?? "Trading"} chart with {data.length} candle
          {data.length !== 1 ? "s" : ""}
        </span>
        <div ref={containerRef} className="w-full" style={{ height }} />
      </div>
    );
  }),
);
