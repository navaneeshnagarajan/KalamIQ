/**
 * RLActionCard — inline chat component rendered when AI calls get_rl_action.
 *
 * Shows:
 * - Action badge (color-coded)
 * - Confidence meter (circular gauge)
 * - State summary (2x4 grid of 8 dimensions)
 * - Reasoning hint based on state
 */

import type { RLActionResponse } from "@/lib/types";
import { cn } from "@/lib/cn";

interface RLActionCardProps {
  data: RLActionResponse;
}

const ACTION_STYLES: Record<
  string,
  { text: string; bg: string; border: string }
> = {
  HOLD: {
    text: "text-moonlight",
    bg: "bg-stardust/40",
    border: "border-cosmic-border/30",
  },
  ADD_POSITION: {
    text: "text-emerald-400",
    bg: "bg-emerald-500/10",
    border: "border-emerald-500/30",
  },
  REDUCE_POSITION: {
    text: "text-amber-400",
    bg: "bg-amber-500/10",
    border: "border-amber-500/30",
  },
  ROLL: {
    text: "text-sky-400",
    bg: "bg-sky-500/10",
    border: "border-sky-500/30",
  },
  HEDGE_DELTA: {
    text: "text-purple-400",
    bg: "bg-purple-500/10",
    border: "border-purple-500/30",
  },
  CLOSE_ALL: {
    text: "text-red-400",
    bg: "bg-red-500/10",
    border: "border-red-500/30",
  },
};

function _reasoningHint(data: RLActionResponse): string {
  const s = data.state_summary;
  const abs_delta = Math.abs(s["delta"] ?? 0);
  const pnl = s["unrealised_pnl"] ?? 0;
  const dte = s["dte"] ?? 0;
  const vix = s["vix"] ?? 0;

  if (data.action_name === "CLOSE_ALL")
    return "Large drawdown or extreme risk — close all positions.";
  if (data.action_name === "HEDGE_DELTA" && abs_delta > 0.5)
    return `High delta exposure (${abs_delta.toFixed(2)}) suggests delta hedging.`;
  if (data.action_name === "ROLL" && dte < 5)
    return `Low DTE (${dte.toFixed(1)}d) — roll to next expiry.`;
  if (data.action_name === "ADD_POSITION" && pnl > 0)
    return `Positive P&L (₹${pnl.toFixed(0)}) — adding to winner.`;
  if (data.action_name === "REDUCE_POSITION" && vix > 20)
    return `High VIX (${vix.toFixed(1)}) — reducing exposure.`;
  return `${data.action_name.replace("_", " ")} based on current market state.`;
}

/** Circular confidence gauge (SVG) */
function ConfidenceGauge({ value }: { value: number }) {
  const pct = Math.max(0, Math.min(value, 1));
  const r = 18;
  const circumference = 2 * Math.PI * r;
  const filled = circumference * pct;
  const empty = circumference - filled;
  const color = pct > 0.65 ? "#22c55e" : pct > 0.45 ? "#f59e0b" : "#ef4444";

  return (
    <div className="flex flex-col items-center gap-0.5">
      <svg width={48} height={48} viewBox="0 0 48 48">
        <circle
          cx={24}
          cy={24}
          r={r}
          fill="none"
          stroke="#1e1e3a"
          strokeWidth={4}
        />
        <circle
          cx={24}
          cy={24}
          r={r}
          fill="none"
          stroke={color}
          strokeWidth={4}
          strokeDasharray={`${filled} ${empty}`}
          strokeLinecap="round"
          transform="rotate(-90 24 24)"
        />
        <text
          x={24}
          y={28}
          textAnchor="middle"
          fill={color}
          fontSize={10}
          fontFamily="monospace"
          fontWeight="bold"
        >
          {Math.round(pct * 100)}%
        </text>
      </svg>
      <span className="text-[10px] text-moonlight/60">confidence</span>
    </div>
  );
}

const STATE_LABELS: Record<string, string> = {
  delta: "Δ delta",
  gamma: "Γ gamma",
  vega: "ν vega",
  theta: "Θ theta",
  unrealised_pnl: "P&L",
  dte: "DTE",
  iv: "IV",
  vix: "VIX",
};

export function RLActionCard({ data }: RLActionCardProps) {
  const style = ACTION_STYLES[data.action_name] ?? ACTION_STYLES["HOLD"];
  const reasoning = _reasoningHint(data);

  return (
    <div
      className={cn(
        "rounded-lg border p-4 space-y-3 backdrop-blur-sm",
        "bg-void/60 border-cosmic-border/40",
      )}
    >
      {/* Header: action badge + confidence */}
      <div className="flex items-center justify-between">
        <span
          className={cn(
            "px-3 py-1 rounded text-sm font-bold tracking-wide border",
            style.text,
            style.bg,
            style.border,
          )}
        >
          {data.action_name.replace("_", " ")}
        </span>
        <ConfidenceGauge value={data.confidence} />
      </div>

      {/* State summary grid */}
      <div className="grid grid-cols-4 gap-1.5">
        {Object.entries(data.state_summary).map(([key, val]) => (
          <div
            key={key}
            className="bg-stardust/20 rounded px-1.5 py-1 text-center"
          >
            <p className="text-[9px] text-moonlight/50 truncate">
              {STATE_LABELS[key] ?? key}
            </p>
            <p className="text-[11px] font-mono text-star-white">
              {typeof val === "number"
                ? Math.abs(val) < 10
                  ? val.toFixed(2)
                  : val.toFixed(0)
                : val}
            </p>
          </div>
        ))}
      </div>

      {/* Reasoning hint */}
      <p className="text-xs text-moonlight/70 italic border-t border-cosmic-border/20 pt-2">
        {reasoning}
      </p>

      {/* Timestamp */}
      <p className="text-[10px] text-moonlight/40 font-mono text-right">
        {new Date(data.timestamp).toLocaleTimeString()}
      </p>
    </div>
  );
}
