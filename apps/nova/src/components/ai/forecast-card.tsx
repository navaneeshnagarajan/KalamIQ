/**
 * ForecastCard — inline chat component rendered when AI calls get_forecast.
 *
 * Shows:
 * - Mini sparkline (Recharts) with mean/low/high bands
 * - Current price
 * - Predicted range: N-bar forecast low-high with mean
 * - Backend label (TTM / Chronos)
 * - Confidence range (band width as % of price)
 */

import {
  Area,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ForecastResponse } from "@/lib/types";
import { cn } from "@/lib/cn";

interface ForecastCardProps {
  data: ForecastResponse;
}

export function ForecastCard({ data }: ForecastCardProps) {
  const bandWidth =
    data.current_price > 0
      ? (
          ((data.high[data.high.length - 1] - data.low[data.low.length - 1]) /
            data.current_price) *
          100
        ).toFixed(1)
      : "—";

  const lastMean = data.mean[data.mean.length - 1] ?? 0;
  const lastLow = data.low[data.low.length - 1] ?? 0;
  const lastHigh = data.high[data.high.length - 1] ?? 0;

  // Build chart data combining current price + forecast bars
  const chartData = [
    {
      bar: "now",
      mean: data.current_price,
      low: data.current_price,
      high: data.current_price,
    },
    ...data.mean.map((m, i) => ({
      bar: `+${i + 1}`,
      mean: m,
      low: data.low[i],
      high: data.high[i],
    })),
  ];

  const backendLabel = data.backend_used.replace("ibm_", "").toUpperCase();

  return (
    <div
      className={cn(
        "rounded-lg border p-4 space-y-3 backdrop-blur-sm",
        "bg-void/60 border-cosmic-border/40",
      )}
    >
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="text-xs text-moonlight font-mono">
            {data.symbol}
          </span>
          <span className="px-2 py-0.5 rounded text-[10px] border border-purple-500/30 bg-purple-500/10 text-purple-400 font-mono">
            {backendLabel}
          </span>
        </div>
        <div className="flex items-center gap-2">
          {data.cached && (
            <span className="text-[10px] text-moonlight/50 bg-stardust/30 px-1.5 py-0.5 rounded">
              cached
            </span>
          )}
          <span className="text-[10px] text-moonlight/40 font-mono">
            {data.horizon}-bar
          </span>
        </div>
      </div>

      {/* Mini sparkline */}
      <div className="h-20 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart
            data={chartData}
            margin={{ top: 2, right: 2, bottom: 2, left: 2 }}
          >
            <XAxis dataKey="bar" hide />
            <YAxis domain={["auto", "auto"]} hide />
            <Tooltip
              contentStyle={{
                background: "#0d0d1a",
                border: "1px solid rgba(168,85,247,0.3)",
                borderRadius: 6,
                fontSize: 10,
                color: "#94a3b8",
              }}
              // eslint-disable-next-line @typescript-eslint/no-explicit-any
              formatter={((value: number) => [value.toFixed(0), ""]) as any}
            />
            {/* Confidence band */}
            <Area
              type="monotone"
              dataKey="high"
              fill="rgba(168,85,247,0.08)"
              stroke="rgba(168,85,247,0.2)"
              strokeWidth={0.5}
            />
            <Area
              type="monotone"
              dataKey="low"
              fill="rgba(168,85,247,0.0)"
              stroke="rgba(168,85,247,0.2)"
              strokeWidth={0.5}
            />
            {/* Mean line */}
            <Line
              type="monotone"
              dataKey="mean"
              stroke="rgba(168,85,247,0.9)"
              strokeWidth={1.5}
              dot={false}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>

      {/* Current price */}
      <div className="flex justify-between text-xs">
        <span className="text-moonlight">Current</span>
        <span className="font-mono text-star-white">
          {data.current_price.toFixed(0)}
        </span>
      </div>

      {/* Predicted range */}
      <div className="flex justify-between text-xs">
        <span className="text-moonlight">{data.horizon}-bar range</span>
        <span className="font-mono">
          <span className="text-red-400">{lastLow.toFixed(0)}</span>
          <span className="text-moonlight/50"> – </span>
          <span className="text-purple-400 font-bold">
            {lastMean.toFixed(0)}
          </span>
          <span className="text-moonlight/50"> – </span>
          <span className="text-emerald-400">{lastHigh.toFixed(0)}</span>
        </span>
      </div>

      {/* Confidence band width */}
      <div className="flex justify-between text-xs">
        <span className="text-moonlight">Band width</span>
        <span className="font-mono text-moonlight/70">{bandWidth}%</span>
      </div>
    </div>
  );
}
