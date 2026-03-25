import { cn } from "@/lib/cn";
import { TIMEFRAMES, type Timeframe } from "@/lib/constants";
import { useAIStore } from "@/stores/ai-store";

interface ChartControlsProps {
  activeTimeframe: Timeframe;
  onTimeframeChange: (tf: Timeframe) => void;
  showAIControls?: boolean;
  className?: string;
}

export function ChartControls({
  activeTimeframe,
  onTimeframeChange,
  showAIControls = false,
  className,
}: ChartControlsProps) {
  const {
    showSignalOverlay,
    showForecastOverlay,
    showPredictedLevels,
    toggleSignalOverlay,
    toggleForecastOverlay,
    togglePredictedLevels,
  } = useAIStore();

  return (
    <div className={cn("flex items-center gap-1 flex-wrap", className)}>
      {TIMEFRAMES.map((tf) => (
        <button
          key={tf.value}
          onClick={() => onTimeframeChange(tf.value)}
          className={cn(
            "px-2 py-1 text-xs font-mono rounded transition-colors",
            tf.value === activeTimeframe
              ? "bg-nova-cyan/20 text-nova-cyan border border-nova-cyan/30"
              : "text-moonlight hover:text-star-white hover:bg-stardust",
          )}
        >
          {tf.label}
        </button>
      ))}

      {showAIControls && (
        <>
          <div className="w-px h-4 bg-cosmic-border/40 mx-1" />

          {/* Signal overlay toggle (brain icon via text) */}
          <button
            onClick={toggleSignalOverlay}
            title="Toggle AI signal overlay"
            className={cn(
              "px-2 py-1 text-xs rounded transition-colors",
              showSignalOverlay
                ? "bg-purple-500/20 text-purple-400 border border-purple-500/30"
                : "text-moonlight hover:text-star-white hover:bg-stardust",
            )}
          >
            AI
          </button>

          {/* Forecast overlay toggle */}
          <button
            onClick={toggleForecastOverlay}
            title="Toggle forecast overlay"
            className={cn(
              "px-2 py-1 text-xs rounded transition-colors",
              showForecastOverlay
                ? "bg-purple-500/20 text-purple-400 border border-purple-500/30"
                : "text-moonlight hover:text-star-white hover:bg-stardust",
            )}
          >
            FC
          </button>

          {/* Predicted levels toggle */}
          <button
            onClick={togglePredictedLevels}
            title="Toggle predicted price levels"
            className={cn(
              "px-2 py-1 text-xs rounded transition-colors",
              showPredictedLevels
                ? "bg-purple-500/20 text-purple-400 border border-purple-500/30"
                : "text-moonlight hover:text-star-white hover:bg-stardust",
            )}
          >
            LVL
          </button>
        </>
      )}
    </div>
  );
}
