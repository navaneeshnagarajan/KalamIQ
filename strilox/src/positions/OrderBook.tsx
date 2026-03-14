/**
 * Order book — today's orders (pending/executed/rejected).
 * Supports cancelling individual pending orders.
 */

import { useCallback, useState } from "react";
import { usePositionStore } from "../store/positionStore";
import { useTradingStore } from "../store/tradingStore";
import { useOpenAlgoREST } from "../hooks/useOpenAlgoREST";
import { useSettingsStore } from "../store/settingsStore";
import { formatINRDecimal, formatTimeIST } from "../utils/formatting";
import { parseOptionSymbol } from "../utils/symbols";
import { playOrderPlaced, playOrderRejected } from "../utils/sound";

export function OrderBook() {
  const orders = usePositionStore((s) => s.orders);
  const loadingOrders = usePositionStore((s) => s.loadingOrders);
  const tradingEnabled = useTradingStore((s) => s.tradingEnabled);
  const soundEnabled = useSettingsStore((s) => s.soundEnabled);

  const { cancelOrder } = useOpenAlgoREST();
  const [cancellingId, setCancellingId] = useState<string | null>(null);

  const handleCancel = useCallback(
    async (orderId: string) => {
      if (!tradingEnabled) return;
      setCancellingId(orderId);
      try {
        await cancelOrder(orderId);
        if (soundEnabled) playOrderPlaced();
      } catch {
        if (soundEnabled) playOrderRejected();
      } finally {
        setCancellingId(null);
      }
    },
    [cancelOrder, tradingEnabled, soundEnabled],
  );

  const statusColor = (status: string) => {
    switch (status) {
      case "COMPLETE":
        return "text-accent-green";
      case "REJECTED":
        return "text-accent-red";
      case "CANCELLED":
        return "text-accent-orange";
      case "PENDING":
      case "OPEN":
      case "TRIGGER_PENDING":
        return "text-accent-yellow";
      default:
        return "text-text-secondary";
    }
  };

  const isPending = (status: string) =>
    status === "PENDING" || status === "OPEN" || status === "TRIGGER_PENDING";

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
              <th className="px-2 py-1.5 text-center font-medium">Type</th>
              <th className="px-2 py-1.5 text-center font-medium">Status</th>
              <th className="px-2 py-1.5 text-center font-medium">Action</th>
            </tr>
          </thead>
          <tbody>
            {orders.length === 0 && (
              <tr>
                <td colSpan={8} className="px-2 py-4 text-center text-text-muted">
                  {loadingOrders ? "Loading..." : "No orders today"}
                </td>
              </tr>
            )}
            {orders.map((order) => {
              const parsed = parseOptionSymbol(order.symbol);
              const displaySymbol = parsed
                ? `${parsed.optionType} ${parsed.strike}`
                : order.symbol;
              const isBuy = order.action === "BUY";

              return (
                <tr
                  key={order.orderId}
                  className="hover:bg-surface-2/50 transition-colors"
                >
                  <td className="px-2 py-1.5 text-left text-text-secondary">
                    {order.timestamp ? formatTimeIST(order.timestamp) : "-"}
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
                      {order.action}
                    </span>
                  </td>
                  <td className="px-2 py-1.5 text-right text-text-primary">
                    {order.filledQuantity > 0
                      ? `${order.filledQuantity}/${order.quantity}`
                      : order.quantity}
                  </td>
                  <td className="px-2 py-1.5 text-right text-text-secondary">
                    {order.averagePrice > 0
                      ? formatINRDecimal(order.averagePrice)
                      : order.price > 0
                        ? formatINRDecimal(order.price)
                        : "MKT"}
                  </td>
                  <td className="px-2 py-1.5 text-center text-text-muted">
                    {order.priceType}
                  </td>
                  <td className={`px-2 py-1.5 text-center ${statusColor(order.status)}`}>
                    {order.status}
                  </td>
                  <td className="px-2 py-1.5 text-center">
                    {isPending(order.status) && (
                      <button
                        onClick={() => handleCancel(order.orderId)}
                        disabled={!tradingEnabled || cancellingId === order.orderId}
                        className={`px-1.5 py-0.5 text-[10px] rounded transition-colors ${
                          tradingEnabled
                            ? "bg-accent-orange/20 text-accent-orange hover:bg-accent-orange/30"
                            : "text-text-muted cursor-not-allowed"
                        }`}
                      >
                        {cancellingId === order.orderId ? "..." : "CANCEL"}
                      </button>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Summary footer */}
      <div className="flex items-center gap-4 px-3 py-1 bg-surface-2 border-t border-surface-3 text-xs text-text-secondary">
        <span>Total: {orders.length}</span>
        <span>Pending: {orders.filter((o) => isPending(o.status)).length}</span>
        <span>Filled: {orders.filter((o) => o.status === "COMPLETE").length}</span>
        <span>Rejected: {orders.filter((o) => o.status === "REJECTED").length}</span>
      </div>
    </div>
  );
}
