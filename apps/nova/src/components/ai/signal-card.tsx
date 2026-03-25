/**
 * SignalCard — inline chat component rendered when AI calls get_lgbm_signal.
 *
 * Shows:
 * - Direction badge (BULLISH/BEARISH/NEUTRAL)
 * - Probability bar
 * - Confidence label
 * - Top 5 features table
 * - Timestamp + cached badge
 */

import type { SignalResponse } from "@/lib/types";
import { cn } from "@/lib/cn";

interface SignalCardProps {
  data: SignalResponse;
}

const DIRECTION_COLORS = {
  BULLISH: {
    text: "text-emerald-400",
    bg: "bg-emerald-500/10",
    border: "border-emerald-500/30",
    bar: "bg-emerald-500",
  },
  BEARISH: {
    text: "text-red-400",
    bg: "bg-red-500/10",
    border: "border-red-500/30",
    bar: "bg-red-500",
  },
  NEUTRAL: {
    text: "text-moonlight",
    bg: "bg-stardust/50",
    border: "border-cosmic-border/30",
    bar: "bg-moonlight",
  },
};

const CONFIDENCE_ICONS: Record<string, string> = {
  HIGH: "●●●",
  MEDIUM: "●●○",
  LOW: "●○○",
};

export function SignalCard({ data }: SignalCardProps) {
  const colors = DIRECTION_COLORS[data.direction];
  const pct = Math.round(data.probability * 100);
  const confidenceIcon = CONFIDENCE_ICONS[data.confidence] ?? "○○○";

  return (
    <div
      className={cn(
        "rounded-lg border p-4 space-y-3 backdrop-blur-sm",
        "bg-void/60",
        "border-cosmic-border/40",
      )}
    >
      {/* Header row */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="text-xs text-moonlight font-mono">
            {data.symbol}
          </span>
          <span
            className={cn(
              "px-2 py-0.5 rounded text-xs font-bold tracking-wider border",
              colors.text,
              colors.bg,
              colors.border,
            )}
          >
            {data.direction}
          </span>
        </div>
        <div className="flex items-center gap-2">
          {data.cached && (
            <span className="text-[10px] text-moonlight/50 bg-stardust/30 px-1.5 py-0.5 rounded">
              cached
            </span>
          )}
          <span className="text-[10px] text-moonlight/40 font-mono">
            {new Date(data.timestamp).toLocaleTimeString()}
          </span>
        </div>
      </div>

      {/* Probability bar */}
      <div className="space-y-1">
        <div className="flex justify-between text-[11px] text-moonlight">
          <span>Probability</span>
          <span className={cn("font-mono font-bold", colors.text)}>{pct}%</span>
        </div>
        <div className="h-2 bg-stardust/40 rounded-full overflow-hidden">
          <div
            className={cn("h-full rounded-full transition-all", colors.bar)}
            style={{ width: `${pct}%` }}
          />
        </div>
      </div>

      {/* Confidence */}
      <div className="flex items-center justify-between text-xs">
        <span className="text-moonlight">Confidence</span>
        <span className={cn("font-mono", colors.text)}>
          {confidenceIcon} {data.confidence}
        </span>
      </div>

      {/* Top features table */}
      {data.top_features.length > 0 && (
        <div className="space-y-1">
          <p className="text-[10px] text-moonlight/60 uppercase tracking-wider">
            Top Features
          </p>
          <div className="space-y-1">
            {data.top_features.slice(0, 5).map((feat) => {
              const impPct = Math.min(
                100,
                data.top_features.length > 0
                  ? (feat.importance /
                      Math.max(...data.top_features.map((f) => f.importance))) *
                      100
                  : 0,
              );
              return (
                <div
                  key={feat.name}
                  className="flex items-center gap-2 text-[11px]"
                >
                  <span className="text-moonlight/70 font-mono w-28 truncate shrink-0">
                    {feat.name}
                  </span>
                  <div className="flex-1 h-1 bg-stardust/30 rounded-full overflow-hidden">
                    <div
                      className="h-full bg-purple-500/60 rounded-full"
                      style={{ width: `${impPct}%` }}
                    />
                  </div>
                  <span className="text-moonlight/50 font-mono w-14 text-right shrink-0">
                    {feat.value.toFixed(4)}
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
