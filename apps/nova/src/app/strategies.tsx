import { useEffect, useCallback } from "react";
import { createFileRoute } from "@tanstack/react-router";
import {
  Brain,
  RefreshCw,
  Activity,
  TrendingUp,
  TrendingDown,
  Gauge,
  AlertTriangle,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { StrategyCard } from "@/components/strategies/strategy-card";
import { StrategyConfig } from "@/components/strategies/strategy-config";
import { useStrategyStore } from "@/stores/strategy-store";
import { cn } from "@/lib/utils";
import type { MarketRegime } from "@/lib/types";

export const Route = createFileRoute("/strategies")({
  component: StrategiesPage,
});

const REGIME_DISPLAY: Record<
  string,
  {
    label: string;
    icon: typeof Activity;
    className: string;
    description: string;
  }
> = {
  trending_up: {
    label: "Trending Up",
    icon: TrendingUp,
    className: "text-profit",
    description: "Bullish momentum -- directional strategies favored",
  },
  trending_down: {
    label: "Trending Down",
    icon: TrendingDown,
    className: "text-loss",
    description: "Bearish momentum -- protective strategies favored",
  },
  rangebound: {
    label: "Rangebound",
    icon: Activity,
    className: "text-nova-cyan",
    description:
      "Low volatility sideways -- premium selling strategies favored",
  },
  volatile: {
    label: "Volatile",
    icon: AlertTriangle,
    className: "text-supernova",
    description: "High VIX + strong trend -- hedge or stay flat",
  },
};

function RegimeGauge({ regime }: { regime: MarketRegime | null }) {
  if (!regime) {
    return (
      <div className="cosmic-card p-4">
        <div className="flex items-center gap-2 text-dim">
          <Gauge size={16} />
          <span className="text-sm">Market regime loading...</span>
        </div>
      </div>
    );
  }

  const display = REGIME_DISPLAY[regime.regime] ?? REGIME_DISPLAY.rangebound;
  const Icon = display.icon;

  return (
    <div className="cosmic-card p-4">
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <Gauge size={16} className="text-moonlight" />
          <span className="text-sm font-medium text-star-white">
            Market Regime
          </span>
        </div>
        <Badge className={cn("bg-opacity-20", display.className)}>
          <Icon size={12} className="mr-1" />
          {display.label}
        </Badge>
      </div>

      <p className="text-xs text-moonlight mb-3">{display.description}</p>

      <div className="grid grid-cols-3 gap-4">
        <div>
          <p className="text-xs text-dim">VIX</p>
          <p className="text-sm font-mono text-star-white">
            {regime.vix.toFixed(2)}
          </p>
        </div>
        <div>
          <p className="text-xs text-dim">ADX</p>
          <p className="text-sm font-mono text-star-white">
            {regime.adx.toFixed(2)}
          </p>
        </div>
        <div>
          <p className="text-xs text-dim">PCR</p>
          <p className="text-sm font-mono text-star-white">
            {regime.pcr.toFixed(3)}
          </p>
        </div>
      </div>

      {regime.suggested_strategies &&
        regime.suggested_strategies.length > 0 && (
          <div className="mt-3 flex items-center gap-1">
            <span className="text-xs text-dim">Suggested:</span>
            {regime.suggested_strategies.map((s) => (
              <Badge key={s} variant="outline" className="text-xs">
                {s.replace("_", " ")}
              </Badge>
            ))}
          </div>
        )}
    </div>
  );
}

function StrategiesPage() {
  const {
    strategies,
    regime,
    loading,
    error,
    activeConfigId,
    setActiveConfigId,
    fetchStrategies,
  } = useStrategyStore();

  // Fetch on mount and poll when strategies are running
  useEffect(() => {
    fetchStrategies();
  }, [fetchStrategies]);

  // Poll every 5s when any strategy is running
  useEffect(() => {
    const hasRunning = strategies.some(
      (s) => s.status === "running" || s.status === "armed",
    );
    if (!hasRunning) return;

    const interval = setInterval(fetchStrategies, 5000);
    return () => clearInterval(interval);
  }, [strategies, fetchStrategies]);

  const activeStrategy =
    strategies.find((s) => s.id === activeConfigId) ?? null;

  const totalPnl = strategies.reduce((acc, s) => acc + s.pnl, 0);
  const runningCount = strategies.filter(
    (s) => s.status === "running" || s.status === "armed",
  ).length;
  const totalTrades = strategies.reduce((acc, s) => acc + s.trades, 0);

  const handleRefresh = useCallback(() => {
    fetchStrategies();
  }, [fetchStrategies]);

  return (
    <div>
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-3">
          <Brain size={22} className="text-nova-cyan" />
          <h1 className="text-2xl font-bold text-star-white">Strategies</h1>
        </div>
        <Button
          variant="ghost"
          size="sm"
          onClick={handleRefresh}
          disabled={loading}
          className="text-moonlight hover:text-star-white"
        >
          <RefreshCw
            size={14}
            className={cn("mr-1", loading && "animate-spin")}
          />
          Refresh
        </Button>
      </div>

      {/* Error banner */}
      {error && (
        <div className="mb-4 rounded-lg bg-loss/10 border border-loss/20 p-3 text-sm text-loss">
          {error}
        </div>
      )}

      {/* Summary bar */}
      <div className="cosmic-card p-4 mb-6">
        <div className="grid grid-cols-3 gap-4 text-center">
          <div>
            <p className="text-xs text-dim">Active Strategies</p>
            <p className="text-lg font-mono font-semibold text-nova-cyan">
              {runningCount}/{strategies.length}
            </p>
          </div>
          <div>
            <p className="text-xs text-dim">Total P&L</p>
            <p
              className={cn(
                "text-lg font-mono font-semibold",
                totalPnl >= 0 ? "text-profit" : "text-loss",
              )}
            >
              {totalPnl >= 0 ? "+" : ""}
              {totalPnl.toLocaleString("en-IN", {
                style: "currency",
                currency: "INR",
              })}
            </p>
          </div>
          <div>
            <p className="text-xs text-dim">Total Trades</p>
            <p className="text-lg font-mono font-semibold text-star-white">
              {totalTrades}
            </p>
          </div>
        </div>
      </div>

      {/* Market Regime */}
      <div className="mb-6">
        <RegimeGauge regime={regime} />
      </div>

      {/* Strategy Cards Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {strategies.map((strategy) => (
          <StrategyCard
            key={strategy.id}
            strategy={strategy}
            onConfigOpen={setActiveConfigId}
          />
        ))}
      </div>

      {/* Empty state */}
      {!loading && strategies.length === 0 && (
        <div className="cosmic-card p-8 text-center mt-4">
          <p className="text-moonlight">No strategies available.</p>
          <p className="mt-2 text-dim text-sm">
            Strategy service may not be running.
          </p>
        </div>
      )}

      {/* Config Dialog */}
      <StrategyConfig
        strategy={activeStrategy}
        open={activeConfigId !== null}
        onClose={() => setActiveConfigId(null)}
      />
    </div>
  );
}
