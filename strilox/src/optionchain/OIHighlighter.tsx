/**
 * OI (Open Interest) highlighter — renders a background bar proportional to OI.
 * Used in the option chain table to visually identify max OI strikes.
 */

import type { ReactNode } from "react";

interface OIHighlighterProps {
  /** OI value for this cell */
  value: number;
  /** Maximum OI in the column (for normalization) */
  max: number;
  /** CE or PE side (determines bar color) */
  side: "ce" | "pe";
  /** Cell content */
  children: ReactNode;
}

export function OIHighlighter({ value, max, side, children }: OIHighlighterProps) {
  if (max <= 0 || value <= 0) {
    return <span className="text-text-muted">{children}</span>;
  }

  const percentage = Math.min((value / max) * 100, 100);
  const isMax = value === max;

  const barColor =
    side === "ce"
      ? isMax
        ? "bg-accent-red/20"
        : "bg-accent-red/8"
      : isMax
        ? "bg-accent-green/20"
        : "bg-accent-green/8";

  const textColor = isMax
    ? side === "ce"
      ? "text-accent-red font-semibold"
      : "text-accent-green font-semibold"
    : "text-text-secondary";

  return (
    <span className="relative inline-flex items-center w-full">
      {/* Background bar */}
      <span
        className={`absolute inset-y-0 rounded-sm ${barColor} ${
          side === "ce" ? "right-0" : "left-0"
        }`}
        style={{
          width: `${percentage}%`,
        }}
      />
      {/* Text */}
      <span className={`relative z-10 w-full ${side === "ce" ? "text-right" : "text-left"} ${textColor}`}>
        {children}
      </span>
    </span>
  );
}
