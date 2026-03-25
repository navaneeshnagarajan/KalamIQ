import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Zap, Shield, AlertTriangle } from "lucide-react";
import type { Strategy } from "@/lib/types";
import { useStrategyStore } from "@/stores/strategy-store";
import { useState } from "react";

interface AutoModeProps {
  strategy: Strategy;
}

export function AutoMode({ strategy }: AutoModeProps) {
  const { startStrategy, stopStrategy } = useStrategyStore();
  const [confirming, setConfirming] = useState(false);
  const [loading, setLoading] = useState(false);

  const isRunning =
    strategy.status === "running" && strategy.mode === "full_auto";

  const handleStartFullAuto = async () => {
    if (!confirming) {
      setConfirming(true);
      return;
    }
    setLoading(true);
    try {
      await startStrategy(strategy.id, "full_auto");
    } catch {
      // Error in store
    } finally {
      setLoading(false);
      setConfirming(false);
    }
  };

  if (isRunning) {
    return (
      <div className="rounded-lg border border-nova-cyan/20 bg-nova-cyan/5 p-4">
        <div className="flex items-center gap-2 mb-3">
          <Zap size={16} className="text-nova-cyan" />
          <span className="text-sm font-medium text-nova-cyan">
            Full Auto Active
          </span>
          <Badge className="bg-nova-cyan/20 text-nova-cyan animate-pulse">
            Live
          </Badge>
        </div>
        <p className="text-xs text-moonlight mb-3">
          AI is managing all trades within risk guardrails. No human approval
          required.
        </p>
        <div className="grid grid-cols-3 gap-2 text-center mb-3">
          <div>
            <p className="text-xs text-dim">Max Loss/Day</p>
            <p className="text-sm font-mono text-star-white">
              {(strategy.config?.risk as Record<string, unknown> | undefined)
                ?.max_loss_per_day
                ? `₹${Number((strategy.config?.risk as Record<string, unknown>).max_loss_per_day).toLocaleString("en-IN")}`
                : "₹10,000"}
            </p>
          </div>
          <div>
            <p className="text-xs text-dim">Max Rolls</p>
            <p className="text-sm font-mono text-star-white">
              {(strategy.config?.max_rolls as number | undefined) ?? 3}
            </p>
          </div>
          <div>
            <p className="text-xs text-dim">Lot Size</p>
            <p className="text-sm font-mono text-star-white">
              {(strategy.config?.lot_size as number | undefined) ?? 75}
            </p>
          </div>
        </div>
        <Button
          variant="destructive"
          size="sm"
          className="w-full"
          onClick={() => stopStrategy(strategy.id)}
        >
          Stop Full Auto
        </Button>
      </div>
    );
  }

  return (
    <div className="rounded-lg border border-cosmic-border bg-stardust/50 p-4">
      <div className="flex items-center gap-2 mb-3">
        <Zap size={16} className="text-nova-purple" />
        <span className="text-sm font-medium text-star-white">
          Full Auto Mode
        </span>
      </div>
      <p className="text-xs text-moonlight mb-3">
        Start fully autonomous trading. The AI will execute entry, adjustments,
        and exits within your configured risk limits.
      </p>

      {/* Risk guardrails display */}
      <div className="flex items-center gap-2 mb-3 text-xs text-dim">
        <Shield size={12} />
        <span>Guardrails: max loss, position limits, exit time</span>
      </div>

      {confirming && (
        <div className="flex items-center gap-2 mb-3 rounded-lg bg-supernova/10 p-2 text-xs text-supernova">
          <AlertTriangle size={14} />
          <span>This will place real orders. Click again to confirm.</span>
        </div>
      )}

      <Button
        size="sm"
        className="w-full bg-nova-purple/20 text-nova-purple hover:bg-nova-purple/30 border border-nova-purple/20"
        onClick={handleStartFullAuto}
        disabled={loading}
      >
        <Zap size={14} className="mr-1" />
        {loading
          ? "Starting..."
          : confirming
            ? "Confirm Full Auto"
            : "Start Full Auto"}
      </Button>
    </div>
  );
}
