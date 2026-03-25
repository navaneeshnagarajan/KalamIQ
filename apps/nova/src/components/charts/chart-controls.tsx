import { cn } from "@/lib/cn";
import { TIMEFRAMES, type Timeframe } from "@/lib/constants";

interface ChartControlsProps {
  activeTimeframe: Timeframe;
  onTimeframeChange: (tf: Timeframe) => void;
  className?: string;
}

export function ChartControls({
  activeTimeframe,
  onTimeframeChange,
  className,
}: ChartControlsProps) {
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
              : "text-moonlight hover:text-star-white hover:bg-stardust"
          )}
        >
          {tf.label}
        </button>
      ))}
    </div>
  );
}
