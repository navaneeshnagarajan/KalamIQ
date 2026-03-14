/**
 * Compact position bar — shows active positions inline with P&L.
 * Displayed at the top of the scalper area for quick reference.
 */

import { usePositionStore } from "../store/positionStore";
import { useTradingStore } from "../store/tradingStore";
import { formatINR, formatINRDecimal, formatQtyWithLots } from "../utils/formatting";
import { parseOptionSymbol } from "../utils/symbols";

export function PositionStrip() {
  const positions = usePositionStore((s) => s.positions);
  const totalMtm = usePositionStore((s) => s.totalMtm);
  const netPnl = usePositionStore((s) => s.netPnl);
  const openPositionCount = usePositionStore((s) => s.openPositionCount);
  const underlying = useTradingStore((s) => s.underlying);

  const openPositions = positions.filter((p) => p.quantity !== 0);

  if (openPositions.length === 0) {
    return (
      <div className="bg-surface-1 border-b border-surface-3 px-3 py-1.5">
        <span className="text-xs text-text-muted">No open positions</span>
      </div>
    );
  }

  return (
    <div className="bg-surface-1 border-b border-surface-3 px-3 py-1">
      <div className="flex items-center gap-3 overflow-x-auto scrollbar-thin">
        {openPositions.map((pos) => {
          const parsed = parseOptionSymbol(pos.symbol);
          const label = parsed
            ? `${parsed.optionType} ${parsed.strike}`
            : pos.symbol;
          const isLong = pos.quantity > 0;
          const pnlColor = pos.unrealizedPnl >= 0 ? "text-accent-green" : "text-accent-red";

          return (
            <div
              key={`${pos.symbol}-${pos.product}`}
              className="flex items-center gap-2 bg-surface-2 rounded px-2 py-0.5 shrink-0"
            >
              <span
                className={`text-[10px] font-semibold px-1 rounded ${
                  isLong ? "bg-accent-green/20 text-accent-green" : "bg-accent-red/20 text-accent-red"
                }`}
              >
                {isLong ? "L" : "S"}
              </span>
              <span className="text-xs font-mono text-text-primary">{label}</span>
              <span className="text-[10px] font-mono text-text-secondary">
                {formatQtyWithLots(pos.quantity, underlying)}
              </span>
              <span className="text-[10px] font-mono text-text-muted">
                @{formatINRDecimal(pos.averagePrice)}
              </span>
              <span className="text-[10px] font-mono text-text-secondary">
                LTP: {formatINRDecimal(pos.ltp)}
              </span>
              <span className={`text-xs font-mono font-semibold ${pnlColor}`}>
                {formatINR(pos.unrealizedPnl, true)}
              </span>
            </div>
          );
        })}

        {/* Total */}
        <div className="ml-auto flex items-center gap-3 shrink-0">
          <div className="flex items-center gap-1">
            <span className="text-[10px] text-text-muted">Positions:</span>
            <span className="text-xs font-mono text-text-primary">{openPositionCount}</span>
          </div>
          <div className="flex items-center gap-1">
            <span className="text-[10px] text-text-muted">Net:</span>
            <span
              className={`text-xs font-mono font-semibold ${
                netPnl >= 0 ? "text-accent-green" : "text-accent-red"
              }`}
            >
              {formatINR(netPnl, true)}
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
