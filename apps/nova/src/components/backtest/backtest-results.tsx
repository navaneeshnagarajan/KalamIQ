import { useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import { Loader2, AlertCircle, CheckCircle2 } from "lucide-react";
import { api } from "@/lib/api-client";
import { useBacktestStore } from "@/stores/backtest-store";
import type { BacktestResult, BacktestStats, BacktestTrade } from "@/lib/types";

function StatCard({
  label,
  value,
  highlight,
}: {
  label: string;
  value: string;
  highlight?: "profit" | "loss" | "neutral";
}) {
  const colorClass =
    highlight === "profit"
      ? "text-profit"
      : highlight === "loss"
        ? "text-loss"
        : "text-star-white";

  return (
    <div className="cosmic-card p-3 text-center">
      <p className="text-moonlight text-xs mb-1">{label}</p>
      <p className={`font-price font-bold text-lg ${colorClass}`}>{value}</p>
    </div>
  );
}

function StatsRow({ stats }: { stats: BacktestStats }) {
  return (
    <div className="grid grid-cols-3 lg:grid-cols-6 gap-3">
      <StatCard
        label="Total P&L"
        value={`₹${stats.total_pnl.toLocaleString("en-IN", { maximumFractionDigits: 0 })}`}
        highlight={stats.total_pnl >= 0 ? "profit" : "loss"}
      />
      <StatCard
        label="Win Rate"
        value={`${(stats.win_rate * 100).toFixed(1)}%`}
        highlight={stats.win_rate >= 0.5 ? "profit" : "loss"}
      />
      <StatCard
        label="Sharpe"
        value={stats.sharpe_ratio.toFixed(2)}
        highlight={
          stats.sharpe_ratio >= 1
            ? "profit"
            : stats.sharpe_ratio < 0
              ? "loss"
              : "neutral"
        }
      />
      <StatCard
        label="Max Drawdown"
        value={`${(stats.max_drawdown * 100).toFixed(1)}%`}
        highlight="loss"
      />
      <StatCard
        label="Profit Factor"
        value={stats.profit_factor.toFixed(2)}
        highlight={stats.profit_factor >= 1.5 ? "profit" : "neutral"}
      />
      <StatCard label="Trades" value={String(stats.total_trades)} />
    </div>
  );
}

function EquityCurveChart({
  data,
}: {
  data: Array<{ date: string; equity: number }>;
}) {
  return (
    <div className="cosmic-card p-4">
      <p className="text-moonlight text-xs mb-3">Equity Curve</p>
      <ResponsiveContainer width="100%" height={240}>
        <AreaChart
          data={data}
          margin={{ top: 5, right: 15, left: 15, bottom: 5 }}
        >
          <defs>
            <linearGradient id="equityGradient" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#00c853" stopOpacity={0.3} />
              <stop offset="95%" stopColor="#00c853" stopOpacity={0.05} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#2d3748" />
          <XAxis
            dataKey="date"
            tick={{ fill: "#a0aec0", fontSize: 10 }}
            stroke="#2d3748"
            interval="preserveStartEnd"
          />
          <YAxis
            tick={{ fill: "#a0aec0", fontSize: 10 }}
            tickFormatter={(v) =>
              `${v >= 0 ? "+" : ""}${(v / 1000).toFixed(0)}K`
            }
            stroke="#2d3748"
          />
          <Tooltip
            contentStyle={{
              background: "#080c18",
              border: "1px solid #2d3748",
              borderRadius: 6,
              color: "#e2e8f0",
            }}
            formatter={(v) => [
              `₹${Number(v).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`,
              "Equity",
            ]}
          />
          <Area
            type="monotone"
            dataKey="equity"
            stroke="#00c853"
            strokeWidth={2}
            fill="url(#equityGradient)"
            dot={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

function TradeLog({ trades }: { trades: BacktestTrade[] }) {
  return (
    <div className="cosmic-card p-4">
      <p className="text-moonlight text-xs mb-3">
        Trade Log ({trades.length} trades)
      </p>
      <div className="overflow-x-auto max-h-64 overflow-y-auto">
        <table className="w-full text-xs">
          <thead className="sticky top-0 bg-void">
            <tr className="text-moonlight border-b border-cosmic-border">
              <th className="text-left py-2 pr-3">Entry</th>
              <th className="text-left py-2 pr-3">Exit</th>
              <th className="text-left py-2 pr-3">Symbol</th>
              <th className="text-right py-2 pr-3">Side</th>
              <th className="text-right py-2 pr-3">Qty</th>
              <th className="text-right py-2 pr-3">Entry ₹</th>
              <th className="text-right py-2 pr-3">Exit ₹</th>
              <th className="text-right py-2 pr-3">P&L</th>
              <th className="text-right py-2">%</th>
            </tr>
          </thead>
          <tbody>
            {trades.map((t, i) => (
              <tr
                key={i}
                className="border-b border-cosmic-border/20 hover:bg-void/50"
              >
                <td className="py-1.5 pr-3 text-moonlight">
                  {t.entry_time.slice(0, 16).replace("T", " ")}
                </td>
                <td className="py-1.5 pr-3 text-moonlight">
                  {t.exit_time.slice(0, 16).replace("T", " ")}
                </td>
                <td className="py-1.5 pr-3 text-star-white font-price">
                  {t.symbol}
                </td>
                <td
                  className={`py-1.5 pr-3 text-right font-medium ${t.side === "BUY" ? "text-profit" : "text-loss"}`}
                >
                  {t.side}
                </td>
                <td className="py-1.5 pr-3 text-right text-moonlight">
                  {t.quantity}
                </td>
                <td className="py-1.5 pr-3 text-right font-price text-moonlight">
                  {t.entry_price.toFixed(2)}
                </td>
                <td className="py-1.5 pr-3 text-right font-price text-moonlight">
                  {t.exit_price.toFixed(2)}
                </td>
                <td
                  className={`py-1.5 pr-3 text-right font-price font-bold ${t.pnl >= 0 ? "text-profit" : "text-loss"}`}
                >
                  {t.pnl >= 0 ? "+" : ""}
                  {t.pnl.toLocaleString("en-IN", { maximumFractionDigits: 0 })}
                </td>
                <td
                  className={`py-1.5 text-right font-price ${t.pnl_pct >= 0 ? "text-profit" : "text-loss"}`}
                >
                  {t.pnl_pct >= 0 ? "+" : ""}
                  {t.pnl_pct.toFixed(1)}%
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function ProgressDisplay({ jobId }: { jobId: string }) {
  const { activeJobs } = useBacktestStore();
  const job = activeJobs[jobId];

  if (!job) return null;

  return (
    <div className="cosmic-card p-6 text-center space-y-4">
      <Loader2 size={32} className="animate-spin text-nova-cyan mx-auto" />
      <p className="text-star-white font-medium capitalize">{job.status}...</p>
      <div>
        <div className="h-2 bg-void rounded-full overflow-hidden">
          <div
            className="h-full rounded-full transition-all duration-500"
            style={{
              width: `${job.progress}%`,
              background: "linear-gradient(90deg, #00e5ff, #00c853)",
            }}
          />
        </div>
        <p className="text-moonlight text-xs mt-1">{job.progress}%</p>
      </div>
    </div>
  );
}

export function BacktestResults({ runId }: { runId: string }) {
  const { updateJobProgress, removeJob } = useBacktestStore();

  const { data, isLoading, error } = useQuery<BacktestResult>({
    queryKey: ["backtest-result", runId],
    queryFn: () => api.get<BacktestResult>(`/backtest/${runId}`),
    refetchInterval: (query) => {
      const status = (query.state.data as BacktestResult | undefined)?.status;
      if (status === "queued" || status === "running") return 2_000;
      return false;
    },
  });

  // Handle status transitions (TanStack Query v5 — no onSuccess, use useEffect)
  useEffect(() => {
    if (!data) return;
    if (data.status === "queued" || data.status === "running") {
      updateJobProgress(runId, 0, data.status);
    } else {
      removeJob(runId);
    }
  }, [data?.status, runId, updateJobProgress, removeJob]);

  if (isLoading) {
    return (
      <div className="space-y-4 animate-pulse">
        {[1, 2, 3].map((i) => (
          <div key={i} className="cosmic-card p-4 h-20 bg-void/50" />
        ))}
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="cosmic-card p-8 text-center">
        <AlertCircle size={32} className="text-loss mx-auto mb-3" />
        <p className="text-loss text-sm">Failed to load backtest result.</p>
      </div>
    );
  }

  if (data.status === "queued" || data.status === "running") {
    return <ProgressDisplay jobId={runId} />;
  }

  if (data.status === "failed") {
    return (
      <div className="cosmic-card p-8 text-center">
        <AlertCircle size={32} className="text-loss mx-auto mb-3" />
        <p className="text-star-white font-medium mb-2">Backtest Failed</p>
        <p className="text-moonlight text-sm">
          {data.error ?? "Unknown error"}
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Success header */}
      <div className="flex items-center gap-2 text-profit">
        <CheckCircle2 size={16} />
        <span className="text-sm font-medium">
          Backtest complete — {data.strategy_id} · {data.symbol}
        </span>
        <span className="text-moonlight text-xs ml-auto">
          {data.started_at
            ? new Date(data.started_at).toLocaleString("en-IN")
            : ""}
        </span>
      </div>

      {/* Stats */}
      {data.stats && (
        <StatsRow
          stats={{
            total_pnl: data.stats!.total_pnl,
            win_rate: data.stats!.win_rate,
            sharpe_ratio: data.stats!.sharpe_ratio,
            max_drawdown: data.stats!.max_drawdown,
            total_trades: data.stats!.total_trades,
            profit_factor: data.stats!.profit_factor,
            avg_trade_return: data.stats!.avg_trade_return,
            annualized_return: data.stats!.annualized_return,
            max_consecutive_wins: 0,
            max_consecutive_losses: 0,
            avg_holding_period_minutes: 0,
          }}
        />
      )}

      {/* Equity curve */}
      {data.equity_curve && data.equity_curve.length > 0 && (
        <EquityCurveChart data={data.equity_curve} />
      )}

      {/* Trade log */}
      {data.trades && data.trades.length > 0 && (
        <TradeLog trades={data.trades} />
      )}
    </div>
  );
}
