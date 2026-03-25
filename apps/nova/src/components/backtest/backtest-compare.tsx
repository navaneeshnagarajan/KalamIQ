import { useQueries } from "@tanstack/react-query";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from "recharts";
import { api } from "@/lib/api-client";
import type { BacktestResult } from "@/lib/types";

const RUN_COLORS = ["#00e5ff", "#00c853", "#f6c90e", "#b39ddb"];

interface CompareMetricRow {
  metric: string;
  values: number[];
  format: (v: number) => string;
  higherIsBetter: boolean;
}

function buildMetricRows(results: BacktestResult[]): CompareMetricRow[] {
  const complete = results.filter((r) => r.status === "complete" && r.metrics);
  if (complete.length === 0) return [];

  return [
    {
      metric: "Total P&L",
      values: complete.map((r) => r.metrics!.totalPnl),
      format: (v) =>
        `₹${v.toLocaleString("en-IN", { maximumFractionDigits: 0 })}`,
      higherIsBetter: true,
    },
    {
      metric: "Win Rate",
      values: complete.map((r) => r.metrics!.winRate * 100),
      format: (v) => `${v.toFixed(1)}%`,
      higherIsBetter: true,
    },
    {
      metric: "Sharpe Ratio",
      values: complete.map((r) => r.metrics!.sharpeRatio),
      format: (v) => v.toFixed(2),
      higherIsBetter: true,
    },
    {
      metric: "Max Drawdown",
      values: complete.map((r) => r.metrics!.maxDrawdown * 100),
      format: (v) => `${v.toFixed(1)}%`,
      higherIsBetter: false,
    },
    {
      metric: "Profit Factor",
      values: complete.map((r) => r.metrics!.profitFactor),
      format: (v) => v.toFixed(2),
      higherIsBetter: true,
    },
    {
      metric: "Total Trades",
      values: complete.map((r) => r.metrics!.totalTrades),
      format: (v) => String(v),
      higherIsBetter: true,
    },
    {
      metric: "Annualized Return",
      values: complete.map((r) => r.metrics!.annualizedReturn * 100),
      format: (v) => `${v.toFixed(1)}%`,
      higherIsBetter: true,
    },
    {
      metric: "Avg Trade Return",
      values: complete.map((r) => r.metrics!.avgTradeReturn * 100),
      format: (v) => `${v.toFixed(2)}%`,
      higherIsBetter: true,
    },
  ];
}

function OverlayChart({ results }: { results: BacktestResult[] }) {
  // Align equity curves by index position
  const withCurves = results.filter(
    (r) => r.status === "complete" && r.equityCurve?.length,
  );
  if (withCurves.length === 0) return null;

  const maxLen = Math.max(...withCurves.map((r) => r.equityCurve!.length));
  const chartData = Array.from({ length: maxLen }, (_, i) => {
    const pt: Record<string, string | number> = { day: i };
    withCurves.forEach((r, ri) => {
      const point = r.equityCurve![i];
      if (point) {
        if (i === 0) pt.date = point.date;
        pt[`run_${ri}`] = point.equity;
      }
    });
    return pt;
  });

  return (
    <div className="cosmic-card p-4">
      <p className="text-moonlight text-xs mb-3">Equity Curve Overlay</p>
      <ResponsiveContainer width="100%" height={280}>
        <LineChart
          data={chartData}
          margin={{ top: 5, right: 15, left: 15, bottom: 5 }}
        >
          <CartesianGrid strokeDasharray="3 3" stroke="#2d3748" />
          <XAxis
            dataKey="day"
            tick={{ fill: "#a0aec0", fontSize: 10 }}
            stroke="#2d3748"
            label={{ value: "Day", fill: "#a0aec0", fontSize: 10 }}
          />
          <YAxis
            tick={{ fill: "#a0aec0", fontSize: 10 }}
            tickFormatter={(v) => `${(v / 1000).toFixed(0)}K`}
            stroke="#2d3748"
          />
          <Tooltip
            contentStyle={{
              background: "#080c18",
              border: "1px solid #2d3748",
              borderRadius: 6,
              color: "#e2e8f0",
            }}
            formatter={(v, name) => {
              const idx = Number(String(name).replace("run_", ""));
              const run = withCurves[idx];
              return [
                `₹${Number(v).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`,
                run ? `${run.strategyId} · ${run.symbol}` : String(name),
              ];
            }}
          />
          <Legend
            formatter={(value) => {
              const idx = Number(value.replace("run_", ""));
              const run = withCurves[idx];
              return run ? `${run.strategyId} (${run.symbol})` : value;
            }}
            wrapperStyle={{ color: "#a0aec0", fontSize: 11 }}
          />
          {withCurves.map((_, i) => (
            <Line
              key={`run_${i}`}
              type="monotone"
              dataKey={`run_${i}`}
              stroke={RUN_COLORS[i % RUN_COLORS.length]}
              strokeWidth={2}
              dot={false}
              connectNulls
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

function StatsTable({ results }: { results: BacktestResult[] }) {
  const complete = results.filter((r) => r.status === "complete" && r.metrics);
  const rows = buildMetricRows(results);
  if (rows.length === 0) return null;

  return (
    <div className="cosmic-card p-4 overflow-x-auto">
      <p className="text-moonlight text-xs mb-3">Metrics Comparison</p>
      <table className="w-full text-sm">
        <thead>
          <tr className="text-moonlight text-xs border-b border-cosmic-border">
            <th className="text-left py-2 pr-4">Metric</th>
            {complete.map((r, i) => (
              <th
                key={r.id}
                className="text-right py-2 pr-4"
                style={{ color: RUN_COLORS[i % RUN_COLORS.length] }}
              >
                {r.strategyId} · {r.symbol}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const best = row.higherIsBetter
              ? Math.max(...row.values)
              : Math.min(...row.values);
            const worst = row.higherIsBetter
              ? Math.min(...row.values)
              : Math.max(...row.values);

            return (
              <tr
                key={row.metric}
                className="border-b border-cosmic-border/20 hover:bg-void/50"
              >
                <td className="py-2 pr-4 text-moonlight">{row.metric}</td>
                {row.values.map((v, i) => {
                  const isBest = v === best;
                  const isWorst = v === worst && row.values.length > 1;
                  return (
                    <td
                      key={i}
                      className={`py-2 pr-4 text-right font-price ${
                        isBest
                          ? "text-profit font-bold"
                          : isWorst
                            ? "text-loss"
                            : "text-star-white"
                      }`}
                    >
                      {row.format(v)}
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function BacktestCompare({ runIds }: { runIds: string[] }) {
  const queries = useQueries({
    queries: runIds.map((id) => ({
      queryKey: ["backtest-result", id],
      queryFn: () => api.get<BacktestResult>(`/backtest/${id}`),
      staleTime: 30_000,
    })),
  });

  const results = queries
    .map((q) => q.data)
    .filter((d): d is BacktestResult => Boolean(d));

  const isLoading = queries.some((q) => q.isLoading);

  if (isLoading) {
    return (
      <div className="space-y-4 animate-pulse">
        <div className="cosmic-card p-4 h-80 bg-void/50" />
        <div className="cosmic-card p-4 h-40 bg-void/50" />
      </div>
    );
  }

  if (results.length === 0) {
    return (
      <div className="cosmic-card p-8 text-center">
        <p className="text-moonlight text-sm">No results to compare.</p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2">
        {results.map((r, i) => (
          <span
            key={r.id}
            className="flex items-center gap-1.5 text-xs px-2 py-1 rounded border border-cosmic-border"
          >
            <span
              className="w-2 h-2 rounded-full"
              style={{ background: RUN_COLORS[i % RUN_COLORS.length] }}
            />
            {r.strategyId} · {r.symbol}
          </span>
        ))}
      </div>
      <OverlayChart results={results} />
      <StatsTable results={results} />
    </div>
  );
}
