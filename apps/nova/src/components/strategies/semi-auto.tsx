import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Eye, Check, X, Bell } from "lucide-react";
import { cn } from "@/lib/utils";
import type { Strategy, StrategySignal } from "@/lib/types";

interface SemiAutoProps {
  strategy: Strategy;
  signals?: StrategySignal[];
  onApprove?: (signalId: string) => void;
  onReject?: (signalId: string) => void;
}

const ACTION_STYLES: Record<string, { label: string; className: string }> = {
  ENTRY: { label: "Entry", className: "bg-profit/20 text-profit" },
  EXIT: { label: "Exit", className: "bg-loss/20 text-loss" },
  ADJUST: { label: "Adjust", className: "bg-supernova/20 text-supernova" },
  HOLD: { label: "Hold", className: "bg-dim/20 text-dim" },
};

export function SemiAuto({
  strategy,
  signals = [],
  onApprove,
  onReject,
}: SemiAutoProps) {
  const isArmed = strategy.status === "armed" && strategy.mode === "semi_auto";
  const isRunning =
    strategy.status === "running" && strategy.mode === "semi_auto";
  const pendingSignals = signals.filter((s) => s.approved === undefined);

  if (!isArmed && !isRunning) {
    return (
      <div className="rounded-lg border border-cosmic-border bg-stardust/50 p-4">
        <div className="flex items-center gap-2 mb-2">
          <Eye size={16} className="text-nova-cyan" />
          <span className="text-sm font-medium text-star-white">
            Semi-Auto Mode
          </span>
        </div>
        <p className="text-xs text-moonlight">
          AI generates signals and sends them to Telegram for your approval
          before executing any trades.
        </p>
      </div>
    );
  }

  return (
    <div className="rounded-lg border border-nova-cyan/20 bg-nova-cyan/5 p-4">
      <div className="flex items-center gap-2 mb-3">
        <Eye size={16} className="text-nova-cyan" />
        <span className="text-sm font-medium text-nova-cyan">
          Semi-Auto Active
        </span>
        <Badge className="bg-nova-cyan/20 text-nova-cyan">
          {isArmed ? "Watching" : "Running"}
        </Badge>
      </div>

      {pendingSignals.length > 0 ? (
        <div className="space-y-2">
          <div className="flex items-center gap-1 text-xs text-supernova mb-2">
            <Bell size={12} />
            <span>
              {pendingSignals.length} signal
              {pendingSignals.length > 1 ? "s" : ""} awaiting approval
            </span>
          </div>

          {pendingSignals.map((signal) => {
            const style = ACTION_STYLES[signal.action] ?? ACTION_STYLES.HOLD;
            return (
              <div
                key={signal.timestamp}
                className="rounded-lg border border-cosmic-border bg-nebula/80 p-3"
              >
                <div className="flex items-center justify-between mb-2">
                  <div className="flex items-center gap-2">
                    <Badge className={style.className}>{style.label}</Badge>
                    <span className="text-sm font-mono text-star-white">
                      {signal.symbol}
                    </span>
                    <span className="text-xs text-moonlight">
                      {signal.side} x {signal.quantity}
                    </span>
                  </div>
                  <span className="text-xs text-dim">
                    {Math.round(signal.confidence * 100)}% conf
                  </span>
                </div>

                {signal.reasoning && (
                  <p className="text-xs text-moonlight mb-2">
                    {signal.reasoning}
                  </p>
                )}

                <div className="flex gap-2">
                  <Button
                    size="sm"
                    className="flex-1 bg-profit/20 text-profit hover:bg-profit/30"
                    onClick={() => onApprove?.(signal.strategyId)}
                  >
                    <Check size={14} className="mr-1" />
                    Approve
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    className="flex-1 text-loss hover:bg-loss/10"
                    onClick={() => onReject?.(signal.strategyId)}
                  >
                    <X size={14} className="mr-1" />
                    Reject
                  </Button>
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        <p className="text-xs text-moonlight">
          Monitoring market conditions. Signals will appear here and on Telegram
          when the strategy detects an opportunity.
        </p>
      )}
    </div>
  );
}
