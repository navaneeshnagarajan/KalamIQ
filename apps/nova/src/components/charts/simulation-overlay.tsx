/**
 * Simulation → Execution overlay for charts (Phase 8C).
 *
 * Shows:
 * - Monte Carlo probability fan (5 percentile bands)
 * - Simulation-derived signal badge (BUY/SELL/HOLD + confidence)
 * - Price target range
 */

import { useQuery } from "@tanstack/react-query";
import { TrendingUp, TrendingDown, Minus, Radar, Loader2 } from "lucide-react";
import { api } from "@/lib/api-client";
import type { SimulationBridgeResponse } from "@/lib/types";

interface SimulationOverlayProps {
  symbol: string;
  currentPrice: number;
}

const BIAS_STYLES = {
  BUY: {
    icon: TrendingUp,
    bg: "bg-profit/10",
    border: "border-profit/30",
    text: "text-profit",
    label: "BUY",
  },
  SELL: {
    icon: TrendingDown,
    bg: "bg-loss/10",
    border: "border-loss/30",
    text: "text-loss",
    label: "SELL",
  },
  HOLD: {
    icon: Minus,
    bg: "bg-moonlight/10",
    border: "border-moonlight/30",
    text: "text-moonlight",
    label: "HOLD",
  },
} as const;

export function SimulationOverlay({
  symbol,
  currentPrice,
}: SimulationOverlayProps) {
  const { data, isLoading } = useQuery({
    queryKey: ["sim-bridge", symbol, currentPrice],
    queryFn: () =>
      api.get<SimulationBridgeResponse>(
        `/simulation/bridge/${symbol}?current_price=${currentPrice}&steps=20`,
      ),
    enabled: !!symbol && currentPrice > 0,
    staleTime: 30_000, // 30s — don't refetch too often
    refetchInterval: 60_000, // 1min
  });

  if (isLoading) {
    return (
      <div className="flex items-center gap-1.5 text-dim text-xs">
        <Loader2 size={12} className="animate-spin" /> Loading simulation...
      </div>
    );
  }

  if (!data?.has_simulation) {
    return null; // No simulation data — don't render anything
  }

  const signal = data.signal;
  const mc = data.monte_carlo;

  return (
    <div className="space-y-3">
      {/* Signal Badge */}
      {signal && <SignalBadge signal={signal} />}

      {/* Monte Carlo Price Targets */}
      {mc && mc.paths.length > 0 && (
        <MonteCarloSummary mc={mc} currentPrice={currentPrice} />
      )}
    </div>
  );
}

function SignalBadge({
  signal,
}: {
  signal: SimulationBridgeResponse["signal"];
}) {
  if (!signal) return null;

  const bias = signal.entry_bias as keyof typeof BIAS_STYLES;
  const style = BIAS_STYLES[bias] || BIAS_STYLES.HOLD;
  const Icon = style.icon;

  return (
    <div
      className={`flex items-center gap-2 px-3 py-2 rounded-lg border ${style.bg} ${style.border}`}
    >
      <Radar size={14} className="text-nova-purple shrink-0" />
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-1.5">
          <Icon size={14} className={style.text} />
          <span className={`text-sm font-medium ${style.text}`}>
            {style.label}
          </span>
          <span className="text-xs text-dim">
            {(signal.confidence * 100).toFixed(0)}% confidence
          </span>
        </div>
        <p className="text-xs text-moonlight mt-0.5 truncate">
          {signal.reasoning}
        </p>
      </div>
      {signal.price_target > 0 && (
        <div className="text-right shrink-0">
          <p className="text-xs text-dim">Target</p>
          <p className="text-sm text-star-white font-mono">
            ₹{signal.price_target.toLocaleString("en-IN")}
          </p>
        </div>
      )}
    </div>
  );
}

function MonteCarloSummary({
  mc,
  currentPrice,
}: {
  mc: SimulationBridgeResponse["monte_carlo"];
  currentPrice: number;
}) {
  if (!mc || mc.paths.length === 0) return null;

  // Get final prices at each percentile
  const getEndPrice = (pct: number) => {
    const path = mc.paths.find((p) => p.percentile === pct);
    return path ? path.prices[path.prices.length - 1] : currentPrice;
  };

  const p5 = getEndPrice(5);
  const p25 = getEndPrice(25);
  const p50 = getEndPrice(50);
  const p75 = getEndPrice(75);
  const p95 = getEndPrice(95);

  const pctChange = (price: number) => {
    const pct = ((price - currentPrice) / currentPrice) * 100;
    return pct >= 0 ? `+${pct.toFixed(1)}%` : `${pct.toFixed(1)}%`;
  };

  return (
    <div className="cosmic-card p-3 space-y-2">
      <p className="text-xs font-medium text-nova-purple uppercase tracking-wide flex items-center gap-1.5">
        <Radar size={11} /> Monte Carlo Fan
      </p>
      <div className="grid grid-cols-5 gap-1 text-center">
        {[
          { label: "5th", price: p5, color: "text-loss" },
          { label: "25th", price: p25, color: "text-loss/70" },
          { label: "50th", price: p50, color: "text-nova-cyan" },
          { label: "75th", price: p75, color: "text-profit/70" },
          { label: "95th", price: p95, color: "text-profit" },
        ].map(({ label, price, color }) => (
          <div key={label}>
            <p className="text-dim text-[10px]">{label}</p>
            <p className={`text-xs font-mono ${color}`}>
              ₹{price.toLocaleString("en-IN", { maximumFractionDigits: 0 })}
            </p>
            <p className={`text-[10px] ${color}`}>{pctChange(price)}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
