import { useRef, useMemo, useState, useCallback } from "react";
import { TradingChart, type TradingChartRef } from "./trading-chart";
import { ChartControls } from "./chart-controls";
import { useHistory } from "@/hooks/use-market-data";
import { useChartSync } from "@/hooks/use-chart-sync";
import { useTradingStore } from "@/stores/trading-store";
import type { Timeframe } from "@/lib/constants";
import type { CandlestickData, Time, MouseEventParams } from "lightweight-charts";

type LayoutMode = "single" | "dual" | "triple" | "quad";

interface MultiChartProps {
  /** Layout mode: 1, 2, 3 (CE|Spot|PE), or 4 charts */
  layout?: LayoutMode;
  /** Chart height per panel */
  chartHeight?: number;
}

export function MultiChart({
  layout = "single",
  chartHeight = 400,
}: MultiChartProps) {
  const activeSymbol = useTradingStore((s) => s.activeSymbol);
  const [timeframe, setTimeframe] = useState<Timeframe>("5m");
  const { onCrosshairMove } = useChartSync();

  const spotRef = useRef<TradingChartRef>(null);

  // Fetch history for the active symbol
  const { data: candles, isLoading } = useHistory(activeSymbol, timeframe);

  // Convert API candles to LW Charts format
  const chartData: CandlestickData<Time>[] = useMemo(() => {
    if (!candles) return [];
    return candles.map((c) => ({
      time: c.time as Time,
      open: c.open,
      high: c.high,
      low: c.low,
      close: c.close,
    }));
  }, [candles]);

  const handleCrosshairMove = useCallback(
    (chartId: string) => (params: MouseEventParams) => {
      onCrosshairMove(chartId, params);
    },
    [onCrosshairMove]
  );

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="text-moonlight text-sm">Loading chart data...</div>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full">
      <ChartControls
        activeTimeframe={timeframe}
        onTimeframeChange={setTimeframe}
        className="p-2 border-b border-cosmic-border"
      />

      <div
        className={
          layout === "single"
            ? "flex-1"
            : layout === "dual"
              ? "flex-1 grid grid-cols-2 gap-px bg-cosmic-border"
              : layout === "triple"
                ? "flex-1 grid grid-cols-3 gap-px bg-cosmic-border"
                : "flex-1 grid grid-cols-2 grid-rows-2 gap-px bg-cosmic-border"
        }
      >
        {/* Spot chart (always shown) */}
        <div className="bg-void min-h-0">
          <TradingChart
            ref={spotRef}
            data={chartData}
            symbol={activeSymbol}
            height={chartHeight}
            chartId="spot"
            onCrosshairMove={handleCrosshairMove("spot")}
          />
        </div>

        {/* CE chart (triple + quad layouts) */}
        {(layout === "triple" || layout === "quad") && (
          <div className="bg-void min-h-0">
            <TradingChart
              data={[]}
              symbol={`${activeSymbol} CE`}
              height={chartHeight}
              chartId="ce"
              onCrosshairMove={handleCrosshairMove("ce")}
            />
          </div>
        )}

        {/* PE chart (triple + quad layouts) */}
        {(layout === "triple" || layout === "quad") && (
          <div className="bg-void min-h-0">
            <TradingChart
              data={[]}
              symbol={`${activeSymbol} PE`}
              height={chartHeight}
              chartId="pe"
              onCrosshairMove={handleCrosshairMove("pe")}
            />
          </div>
        )}

        {/* Extra chart (dual + quad layouts, not triple) */}
        {(layout === "dual" || layout === "quad") && (
          <div className="bg-void min-h-0">
            <TradingChart
              data={chartData}
              symbol={`${activeSymbol} (2)`}
              height={chartHeight}
              chartId="extra"
              onCrosshairMove={handleCrosshairMove("extra")}
            />
          </div>
        )}
      </div>
    </div>
  );
}
