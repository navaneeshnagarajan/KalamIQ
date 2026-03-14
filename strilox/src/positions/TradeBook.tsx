/**
 * Trade book — executed trades for today.
 */

import { usePositionStore } from "../store/positionStore";
import { formatINRDecimal, formatTimeIST } from "../utils/formatting";
import { parseOptionSymbol } from "../utils/symbols";

export function TradeBook() {
  const trades = usePositionStore((s) => s.trades);
  const loadingTrades = usePositionStore((s) => s.loadingTrades);

  return (
    <div className="flex flex-col h-full">
      <div className="flex-1 overflow-auto scrollbar-thin">
        <table className="w-full text-xs font-mono">
          <thead className="sticky top-0 bg-surface-1 z-10">
            <tr className="text-text-muted">
              <th className="px-2 py-1.5 text-left font-medium">Time</th>
              <th className="px-2 py-1.5 text-left font-medium">Symbol</th>
              <th className="px-2 py-1.5 text-center font-medium">Action</th>
              <th className="px-2 py-1.5 text-right font-medium">Qty</th>
              <th className="px-2 py-1.5 text-right font-medium">Price</th>
              <th className="px-2 py-1.5 text-center font-medium">Product</th>
              <th className="px-2 py-1.5 text-left font-medium">Trade ID</th>
            </tr>
          </thead>
          <tbody>
            {trades.length === 0 && (
              <tr>
                <td colSpan={7} className="px-2 py-4 text-center text-text-muted">
                  {loadingTrades ? "Loading..." : "No trades today"}
                </td>
              </tr>
            )}
            {trades.map((trade) => {
              const parsed = parseOptionSymbol(trade.symbol);
              const displaySymbol = parsed
                ? `${parsed.underlying} ${parsed.optionType} ${parsed.strike}`
                : trade.symbol;
              const isBuy = trade.action === "BUY";

              return (
                <tr
                  key={trade.tradeId}
                  className="hover:bg-surface-2/50 transition-colors"
                >
                  <td className="px-2 py-1.5 text-left text-text-secondary">
                    {trade.timestamp ? formatTimeIST(trade.timestamp) : "-"}
                  </td>
                  <td className="px-2 py-1.5 text-left text-text-primary">
                    {displaySymbol}
                  </td>
                  <td className="px-2 py-1.5 text-center">
                    <span
                      className={`text-[9px] font-bold px-1.5 rounded ${
                        isBuy
                          ? "bg-accent-green/20 text-accent-green"
                          : "bg-accent-red/20 text-accent-red"
                      }`}
                    >
                      {trade.action}
                    </span>
                  </td>
                  <td className="px-2 py-1.5 text-right text-text-primary">
                    {trade.quantity}
                  </td>
                  <td className="px-2 py-1.5 text-right text-text-primary">
                    {formatINRDecimal(trade.price)}
                  </td>
                  <td className="px-2 py-1.5 text-center text-text-muted">
                    {trade.product}
                  </td>
                  <td className="px-2 py-1.5 text-left text-text-muted truncate max-w-[100px]">
                    {trade.tradeId}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Summary footer */}
      <div className="flex items-center gap-4 px-3 py-1 bg-surface-2 border-t border-surface-3 text-xs text-text-secondary">
        <span>Total trades: {trades.length}</span>
        <span>Buy: {trades.filter((t) => t.action === "BUY").length}</span>
        <span>Sell: {trades.filter((t) => t.action === "SELL").length}</span>
      </div>
    </div>
  );
}
