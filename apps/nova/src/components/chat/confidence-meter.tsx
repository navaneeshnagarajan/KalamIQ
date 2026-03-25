/**
 * Confidence meter — visual trust score display.
 *
 * Shows a 0-100% confidence bar with color coding:
 * - 80-100%: Green (high confidence)
 * - 50-79%: Yellow (moderate)
 * - 0-49%: Red (low confidence)
 *
 * Spec ref: Section 5 (Trust & Transparency)
 */
import { cn } from "../../lib/cn";

interface ConfidenceMeterProps {
  confidence: number; // 0-100
  compact?: boolean;
}

export function ConfidenceMeter({
  confidence,
  compact = false,
}: ConfidenceMeterProps) {
  const clampedConfidence = Math.max(0, Math.min(100, confidence));

  const color =
    clampedConfidence >= 80
      ? "bg-profit"
      : clampedConfidence >= 50
        ? "bg-supernova"
        : "bg-loss";

  const textColor =
    clampedConfidence >= 80
      ? "text-profit"
      : clampedConfidence >= 50
        ? "text-supernova"
        : "text-loss";

  if (compact) {
    return (
      <span className={cn("text-xs font-mono", textColor)}>
        {clampedConfidence}%
      </span>
    );
  }

  return (
    <div className="flex items-center gap-2">
      <div className="flex-1 h-1.5 bg-stardust rounded-full overflow-hidden max-w-[60px]">
        <div
          className={cn(
            "h-full rounded-full transition-all duration-500",
            color,
          )}
          style={{ width: `${clampedConfidence}%` }}
        />
      </div>
      <span className={cn("text-xs font-mono", textColor)}>
        {clampedConfidence}%
      </span>
    </div>
  );
}
