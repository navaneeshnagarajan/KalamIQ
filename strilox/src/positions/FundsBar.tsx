/**
 * Funds bar — available margin / used margin display.
 * Compact horizontal bar shown in the header area.
 */

import { usePositionStore } from "../store/positionStore";
import { formatINR } from "../utils/formatting";

export function FundsBar() {
  const funds = usePositionStore((s) => s.funds);
  const loadingFunds = usePositionStore((s) => s.loadingFunds);

  if (!funds && !loadingFunds) {
    return null;
  }

  if (loadingFunds && !funds) {
    return (
      <div className="flex items-center gap-2 text-xs text-text-muted">
        <div className="w-3 h-3 border border-accent-blue border-t-transparent rounded-full animate-spin" />
        Loading funds...
      </div>
    );
  }

  if (!funds) return null;

  const utilization = funds.totalMargin > 0 ? (funds.usedMargin / funds.totalMargin) * 100 : 0;
  const utilizationColor =
    utilization > 80
      ? "text-accent-red"
      : utilization > 60
        ? "text-accent-orange"
        : "text-accent-green";

  return (
    <div className="flex items-center gap-4 text-xs">
      {/* Available */}
      <div className="flex items-center gap-1">
        <span className="text-text-muted">Available:</span>
        <span className="font-mono font-semibold text-accent-green">
          {formatINR(funds.availableCash)}
        </span>
      </div>

      {/* Used */}
      <div className="flex items-center gap-1">
        <span className="text-text-muted">Used:</span>
        <span className="font-mono text-text-secondary">
          {formatINR(funds.usedMargin)}
        </span>
      </div>

      {/* M2M */}
      {(funds.m2mUnrealized !== 0 || funds.m2mRealized !== 0) && (
        <div className="flex items-center gap-1">
          <span className="text-text-muted">M2M:</span>
          <span
            className={`font-mono ${
              funds.m2mUnrealized >= 0 ? "text-accent-green" : "text-accent-red"
            }`}
          >
            {formatINR(funds.m2mUnrealized, true)}
          </span>
        </div>
      )}

      {/* Utilization bar */}
      <div className="flex items-center gap-1.5">
        <div className="w-16 h-1.5 bg-surface-3 rounded-full overflow-hidden">
          <div
            className={`h-full rounded-full transition-all ${
              utilization > 80
                ? "bg-accent-red"
                : utilization > 60
                  ? "bg-accent-orange"
                  : "bg-accent-green"
            }`}
            style={{ width: `${Math.min(utilization, 100)}%` }}
          />
        </div>
        <span className={`font-mono text-[10px] ${utilizationColor}`}>
          {utilization.toFixed(0)}%
        </span>
      </div>
    </div>
  );
}
