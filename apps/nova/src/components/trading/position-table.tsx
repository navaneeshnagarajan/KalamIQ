import { X } from "lucide-react";
import { cn } from "@/lib/cn";
import { usePositions, useClosePosition } from "@/hooks/use-positions";
import {
  formatINR,
  formatPrice,
  formatPercent,
  pnlColor,
  pnlSign,
} from "@/lib/format";

export function PositionTable() {
  const { data: positions, isLoading, error } = usePositions();
  const closePosition = useClosePosition();

  const handleClose = (symbol: string) => {
    const key = `close_${symbol}_${Date.now()}`;
    closePosition.mutate({
      symbol,
      idempotencyKey: key,
    });
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-full py-8">
        <div className="text-moonlight text-sm">Loading positions...</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex items-center justify-center h-full py-8">
        <div className="text-loss text-sm">Failed to load positions</div>
      </div>
    );
  }

  if (!positions || positions.length === 0) {
    return (
      <div className="flex items-center justify-center h-full py-8">
        <div className="text-dim text-sm">No open positions</div>
      </div>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-xs">
        <thead>
          <tr className="border-b border-cosmic-border text-moonlight">
            <th className="text-left px-3 py-2 font-medium">Symbol</th>
            <th className="text-right px-3 py-2 font-medium">Qty</th>
            <th className="text-right px-3 py-2 font-medium">Avg</th>
            <th className="text-right px-3 py-2 font-medium">LTP</th>
            <th className="text-right px-3 py-2 font-medium">P&amp;L</th>
            <th className="text-right px-3 py-2 font-medium">P&amp;L %</th>
            <th className="text-center px-3 py-2 font-medium"></th>
          </tr>
        </thead>
        <tbody>
          {positions.map((pos) => {
            const pnl = pos.pnl ?? (pos.ltp - pos.avgPrice) * pos.quantity;
            const pnlPct =
              pos.pnlPercent ??
              (pos.avgPrice
                ? ((pos.ltp - pos.avgPrice) / pos.avgPrice) * 100
                : 0);
            return (
              <tr
                key={pos.symbol}
                className="border-b border-cosmic-border/50 hover:bg-stardust/50 transition-colors"
              >
                <td className="px-3 py-2 text-star-white font-medium">
                  {pos.symbol}
                  <span className="ml-1 text-dim">
                    {pos.side === "BUY" ? "L" : "S"}
                  </span>
                </td>
                <td className="px-3 py-2 text-right font-mono text-star-white">
                  {pos.quantity}
                </td>
                <td className="px-3 py-2 text-right font-mono text-moonlight">
                  {formatPrice(pos.avgPrice)}
                </td>
                <td className="px-3 py-2 text-right font-mono text-star-white">
                  {formatPrice(pos.ltp)}
                </td>
                <td
                  className={cn(
                    "px-3 py-2 text-right font-mono font-medium",
                    pnlColor(pnl),
                  )}
                >
                  {pnlSign(pnl)}
                  {formatINR(Math.abs(pnl))}
                </td>
                <td
                  className={cn(
                    "px-3 py-2 text-right font-mono",
                    pnlColor(pnlPct),
                  )}
                >
                  {formatPercent(pnlPct)}
                </td>
                <td className="px-3 py-2 text-center">
                  <button
                    onClick={() => handleClose(pos.symbol)}
                    disabled={closePosition.isPending}
                    className="p-1 rounded hover:bg-loss/20 text-dim hover:text-loss transition-colors disabled:opacity-50"
                    title="Close position"
                    aria-label={`Close position for ${pos.symbol}`}
                  >
                    <X size={14} />
                  </button>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
