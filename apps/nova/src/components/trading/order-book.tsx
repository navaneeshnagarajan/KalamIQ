import { useOrders } from "@/hooks/use-positions";
import { formatPrice, formatTime } from "@/lib/format";
import { cn } from "@/lib/cn";

export function OrderBook() {
  const { data: orders, isLoading } = useOrders();

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-full py-8">
        <div className="text-moonlight text-sm">Loading orders...</div>
      </div>
    );
  }

  if (!orders || orders.length === 0) {
    return (
      <div className="flex items-center justify-center h-full py-8">
        <div className="text-dim text-sm">No open orders</div>
      </div>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-xs">
        <thead>
          <tr className="border-b border-cosmic-border text-moonlight">
            <th className="text-left px-3 py-2 font-medium">Time</th>
            <th className="text-left px-3 py-2 font-medium">Symbol</th>
            <th className="text-center px-3 py-2 font-medium">Side</th>
            <th className="text-right px-3 py-2 font-medium">Qty</th>
            <th className="text-right px-3 py-2 font-medium">Price</th>
            <th className="text-center px-3 py-2 font-medium">Status</th>
          </tr>
        </thead>
        <tbody>
          {orders.map((order) => (
            <tr
              key={order.orderId}
              className="border-b border-cosmic-border/50 hover:bg-stardust/50"
            >
              <td className="px-3 py-2 font-mono text-dim">
                {order.timestamp ? formatTime(order.timestamp) : "--"}
              </td>
              <td className="px-3 py-2 text-star-white">{order.symbol}</td>
              <td className="px-3 py-2 text-center">
                <span
                  className={cn(
                    "px-1.5 py-0.5 rounded text-[10px] font-semibold",
                    order.side === "BUY"
                      ? "bg-profit/10 text-profit"
                      : "bg-loss/10 text-loss"
                  )}
                >
                  {order.side}
                </span>
              </td>
              <td className="px-3 py-2 text-right font-mono text-star-white">
                {order.quantity}
              </td>
              <td className="px-3 py-2 text-right font-mono text-moonlight">
                {order.price > 0 ? formatPrice(order.price) : "MKT"}
              </td>
              <td className="px-3 py-2 text-center">
                <span
                  className={cn(
                    "px-1.5 py-0.5 rounded text-[10px]",
                    order.status === "COMPLETE"
                      ? "bg-profit/10 text-profit"
                      : order.status === "REJECTED" ||
                          order.status === "CANCELLED"
                        ? "bg-loss/10 text-loss"
                        : "bg-supernova/10 text-supernova"
                  )}
                >
                  {order.status}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
