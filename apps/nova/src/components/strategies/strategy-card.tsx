import { useState } from "react";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  CardAction,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Play,
  Square,
  Settings,
  TrendingUp,
  Activity,
  Zap,
  Target,
  AlertTriangle,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { formatINR } from "@/lib/format";
import type { Strategy, StrategyStatus, TradingMode } from "@/lib/types";
import { useStrategyStore } from "@/stores/strategy-store";

const STRATEGY_ICONS: Record<string, typeof Activity> = {
  straddle: Target,
  strangle: Zap,
  orb_scalp: TrendingUp,
};

const STATUS_STYLES: Record<
  StrategyStatus,
  { label: string; className: string }
> = {
  idle: {
    label: "Idle",
    className: "bg-dim/20 text-dim",
  },
  running: {
    label: "Running",
    className: "bg-nova-cyan/20 text-nova-cyan animate-pulse",
  },
  armed: {
    label: "Armed",
    className: "bg-nova-purple/20 text-nova-purple animate-pulse",
  },
  paused: {
    label: "Paused",
    className: "bg-supernova/20 text-supernova",
  },
  error: {
    label: "Error",
    className: "bg-loss/20 text-loss",
  },
};

const MODE_LABELS: Record<TradingMode, string> = {
  full_auto: "Full Auto",
  semi_auto: "Semi Auto",
  manual: "Manual",
};

interface StrategyCardProps {
  strategy: Strategy;
  onConfigOpen: (id: string) => void;
}

export function StrategyCard({ strategy, onConfigOpen }: StrategyCardProps) {
  const { startStrategy, stopStrategy } = useStrategyStore();
  const [starting, setStarting] = useState(false);
  const [stopping, setStopping] = useState(false);

  const Icon = STRATEGY_ICONS[strategy.id] ?? Activity;
  const statusStyle = STATUS_STYLES[strategy.status] ?? STATUS_STYLES.idle;
  const isRunning =
    strategy.status === "running" || strategy.status === "armed";

  const handleStart = async (mode: TradingMode) => {
    setStarting(true);
    try {
      await startStrategy(strategy.id, mode);
    } catch {
      // Error handled in store
    } finally {
      setStarting(false);
    }
  };

  const handleStop = async () => {
    setStopping(true);
    try {
      await stopStrategy(strategy.id);
    } catch {
      // Error handled in store
    } finally {
      setStopping(false);
    }
  };

  return (
    <Card
      className={cn(
        "cosmic-card transition-all duration-300",
        isRunning &&
          "ring-1 ring-nova-cyan/30 shadow-[0_0_20px_rgba(6,214,160,0.08)]",
      )}
    >
      <CardHeader>
        <div className="flex items-center gap-2">
          <div
            className={cn(
              "flex h-8 w-8 items-center justify-center rounded-lg",
              isRunning
                ? "bg-nova-cyan/10 text-nova-cyan"
                : "bg-stardust text-moonlight",
            )}
          >
            <Icon size={16} />
          </div>
          <div>
            <CardTitle className="text-star-white text-sm">
              {strategy.displayName}
            </CardTitle>
            <p className="text-xs text-dim mt-0.5">
              {MODE_LABELS[strategy.mode]}
            </p>
          </div>
        </div>
        <CardAction>
          <Badge className={statusStyle.className}>{statusStyle.label}</Badge>
        </CardAction>
      </CardHeader>

      <CardContent>
        {/* P&L and Trades */}
        <div className="grid grid-cols-2 gap-4 mb-4">
          <div>
            <p className="text-xs text-dim mb-1">P&L Today</p>
            <p
              className={cn(
                "text-lg font-mono font-semibold",
                strategy.pnl >= 0 ? "text-profit" : "text-loss",
              )}
            >
              {strategy.pnl >= 0 ? "+" : ""}
              {formatINR(strategy.pnl)}
            </p>
          </div>
          <div>
            <p className="text-xs text-dim mb-1">Trades</p>
            <p className="text-lg font-mono font-semibold text-star-white">
              {strategy.trades}
            </p>
          </div>
        </div>

        {/* Error message */}
        {strategy.status === "error" && strategy.lastSignal && (
          <div className="flex items-center gap-2 mb-4 rounded-lg bg-loss/10 p-2 text-xs text-loss">
            <AlertTriangle size={14} />
            <span className="truncate">{strategy.lastSignal}</span>
          </div>
        )}

        {/* Controls */}
        <div className="flex items-center gap-2">
          {isRunning ? (
            <Button
              variant="destructive"
              size="sm"
              className="flex-1"
              onClick={handleStop}
              disabled={stopping}
            >
              <Square size={14} className="mr-1" />
              {stopping ? "Stopping..." : "Stop"}
            </Button>
          ) : (
            <>
              <Button
                size="sm"
                className="flex-1 bg-nova-cyan/20 text-nova-cyan hover:bg-nova-cyan/30 border-nova-cyan/20"
                onClick={() => handleStart("semi_auto")}
                disabled={starting}
              >
                <Play size={14} className="mr-1" />
                {starting ? "Starting..." : "Semi-Auto"}
              </Button>
              <Button
                size="sm"
                variant="outline"
                className="border-nova-purple/30 text-nova-purple hover:bg-nova-purple/10"
                onClick={() => handleStart("full_auto")}
                disabled={starting}
              >
                <Zap size={14} className="mr-1" />
                Auto
              </Button>
            </>
          )}
          <Button
            size="sm"
            variant="ghost"
            className="text-moonlight hover:text-star-white"
            onClick={() => onConfigOpen(strategy.id)}
          >
            <Settings size={14} />
          </Button>
        </div>

        {/* Started at */}
        {strategy.startedAt && (
          <p className="text-xs text-dim mt-3">
            Started: {new Date(strategy.startedAt).toLocaleTimeString("en-IN")}
          </p>
        )}
      </CardContent>
    </Card>
  );
}
