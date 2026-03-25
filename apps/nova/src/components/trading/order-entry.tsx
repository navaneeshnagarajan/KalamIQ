import { useState } from "react";
import { ArrowUpCircle, ArrowDownCircle } from "lucide-react";
import { cn } from "@/lib/cn";
import { useTradingStore } from "@/stores/trading-store";
import { usePlaceOrder } from "@/hooks/use-positions";
import { LOT_SIZES } from "@/lib/constants";
import { formatPrice } from "@/lib/format";
import { toast } from "sonner";
import type { OrderType } from "@/lib/types";

export function OrderEntry() {
  const { activeSymbol, prices, orderForm, setOrderForm, resetOrderForm } =
    useTradingStore();
  const placeOrder = usePlaceOrder();

  const currentPrice = prices[activeSymbol]?.ltp ?? 0;
  const lotSize = LOT_SIZES[activeSymbol] ?? 1;

  const [localQty, setLocalQty] = useState(lotSize.toString());

  const handleSubmit = () => {
    const quantity = parseInt(localQty, 10);
    if (!quantity || quantity <= 0) {
      toast.error("Quantity must be greater than 0");
      return;
    }

    const idempotencyKey = `ui_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;

    placeOrder.mutate(
      {
        symbol: activeSymbol,
        side: orderForm.side,
        quantity,
        orderType: orderForm.orderType,
        price: orderForm.orderType === "LIMIT" ? orderForm.price : undefined,
        triggerPrice:
          orderForm.orderType === "SL" || orderForm.orderType === "SL-M"
            ? orderForm.triggerPrice
            : undefined,
        idempotencyKey,
      },
      {
        onSuccess: () => {
          toast.success(
            `${orderForm.side} ${quantity} ${activeSymbol} @ ${orderForm.orderType}`,
          );
          resetOrderForm();
          setLocalQty(lotSize.toString());
        },
        onError: (err) => {
          toast.error(`Order failed: ${err.message}`);
        },
      },
    );
  };

  return (
    <div className="flex flex-col gap-3 p-3">
      {/* Symbol + LTP */}
      <div className="flex items-center justify-between">
        <span className="text-sm font-semibold text-star-white">
          {activeSymbol}
        </span>
        <span className="font-mono text-sm text-star-white">
          {currentPrice > 0 ? formatPrice(currentPrice) : "--"}
        </span>
      </div>

      {/* BUY / SELL toggle */}
      <div className="grid grid-cols-2 gap-2">
        <button
          onClick={() => setOrderForm({ side: "BUY" })}
          className={cn(
            "flex items-center justify-center gap-1.5 py-2 rounded-lg text-xs font-semibold transition-all",
            orderForm.side === "BUY"
              ? "bg-profit/20 text-profit border border-profit/30"
              : "bg-stardust text-moonlight border border-cosmic-border hover:bg-profit/10 hover:text-profit",
          )}
        >
          <ArrowUpCircle size={14} />
          BUY
        </button>
        <button
          onClick={() => setOrderForm({ side: "SELL" })}
          className={cn(
            "flex items-center justify-center gap-1.5 py-2 rounded-lg text-xs font-semibold transition-all",
            orderForm.side === "SELL"
              ? "bg-loss/20 text-loss border border-loss/30"
              : "bg-stardust text-moonlight border border-cosmic-border hover:bg-loss/10 hover:text-loss",
          )}
        >
          <ArrowDownCircle size={14} />
          SELL
        </button>
      </div>

      {/* Order type */}
      <div className="flex gap-1">
        {(["MARKET", "LIMIT", "SL", "SL-M"] as OrderType[]).map((ot) => (
          <button
            key={ot}
            onClick={() => setOrderForm({ orderType: ot })}
            className={cn(
              "flex-1 py-1 text-xs rounded transition-colors",
              orderForm.orderType === ot
                ? "bg-nova-purple/20 text-nova-purple border border-nova-purple/30"
                : "text-moonlight hover:text-star-white hover:bg-stardust",
            )}
          >
            {ot}
          </button>
        ))}
      </div>

      {/* Quantity */}
      <div>
        <label
          htmlFor="order-quantity"
          className="text-xs text-moonlight mb-1 block"
        >
          Quantity (lot = {lotSize})
        </label>
        <div className="flex gap-1">
          <button
            onClick={() =>
              setLocalQty(
                String(Math.max(lotSize, parseInt(localQty) - lotSize)),
              )
            }
            className="px-2 py-1 bg-stardust rounded text-moonlight hover:text-star-white text-xs"
          >
            -
          </button>
          <input
            id="order-quantity"
            type="number"
            value={localQty}
            onChange={(e) => setLocalQty(e.target.value)}
            className="flex-1 px-2 py-1 text-center text-xs font-mono bg-stardust border border-cosmic-border rounded text-star-white focus:outline-none focus:border-nova-cyan/50"
          />
          <button
            onClick={() => setLocalQty(String(parseInt(localQty) + lotSize))}
            className="px-2 py-1 bg-stardust rounded text-moonlight hover:text-star-white text-xs"
          >
            +
          </button>
        </div>
      </div>

      {/* Price (for LIMIT/SL orders) */}
      {(orderForm.orderType === "LIMIT" || orderForm.orderType === "SL") && (
        <div>
          <label
            htmlFor="order-price"
            className="text-xs text-moonlight mb-1 block"
          >
            Price
          </label>
          <input
            id="order-price"
            type="number"
            step="0.05"
            value={orderForm.price || ""}
            onChange={(e) =>
              setOrderForm({ price: parseFloat(e.target.value) || 0 })
            }
            placeholder={currentPrice > 0 ? formatPrice(currentPrice) : "0.00"}
            className="w-full px-2 py-1 text-xs font-mono bg-stardust border border-cosmic-border rounded text-star-white focus:outline-none focus:border-nova-cyan/50"
          />
        </div>
      )}

      {/* Trigger price (for SL/SL-M orders) */}
      {(orderForm.orderType === "SL" || orderForm.orderType === "SL-M") && (
        <div>
          <label
            htmlFor="order-trigger-price"
            className="text-xs text-moonlight mb-1 block"
          >
            Trigger Price
          </label>
          <input
            id="order-trigger-price"
            type="number"
            step="0.05"
            value={orderForm.triggerPrice || ""}
            onChange={(e) =>
              setOrderForm({ triggerPrice: parseFloat(e.target.value) || 0 })
            }
            className="w-full px-2 py-1 text-xs font-mono bg-stardust border border-cosmic-border rounded text-star-white focus:outline-none focus:border-nova-cyan/50"
          />
        </div>
      )}

      {/* Submit */}
      <button
        onClick={handleSubmit}
        disabled={placeOrder.isPending}
        className={cn(
          "w-full py-2.5 rounded-lg text-sm font-semibold transition-all disabled:opacity-50",
          orderForm.side === "BUY"
            ? "bg-profit text-void hover:bg-profit/90"
            : "bg-loss text-star-white hover:bg-loss/90",
        )}
      >
        {placeOrder.isPending
          ? "Placing..."
          : `${orderForm.side} ${localQty} ${activeSymbol}`}
      </button>
    </div>
  );
}
