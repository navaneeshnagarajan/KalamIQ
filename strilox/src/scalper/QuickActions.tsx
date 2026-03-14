/**
 * Quick action bar — partial exits (25/50/75/100%), SL/target inputs.
 */

import { useCallback, useState } from "react";
import { useTradingStore } from "../store/tradingStore";
import { usePositionStore } from "../store/positionStore";
import { useSettingsStore } from "../store/settingsStore";
import { useOpenAlgoREST } from "../hooks/useOpenAlgoREST";
import { getOptionExchange } from "../utils/symbols";
import { roundToLot, getLotSize, formatINR } from "../utils/formatting";
import { playOrderPlaced, playOrderRejected } from "../utils/sound";
import { OrderConfirmDialog } from "./OrderConfirmDialog";

export function QuickActions() {
  const underlying = useTradingStore((s) => s.underlying);
  const ceSymbol = useTradingStore((s) => s.ceSymbol);
  const peSymbol = useTradingStore((s) => s.peSymbol);
  const canTrade = useTradingStore((s) => s.canTrade);
  const product = useTradingStore((s) => s.product);
  const tradingEnabled = useTradingStore((s) => s.tradingEnabled);

  const positions = usePositionStore((s) => s.positions);
  const totalMtm = usePositionStore((s) => s.totalMtm);
  const netPnl = usePositionStore((s) => s.netPnl);

  const confirmCloseAll = useSettingsStore((s) => s.confirmCloseAll);
  const confirmCancelAll = useSettingsStore((s) => s.confirmCancelAll);
  const soundEnabled = useSettingsStore((s) => s.soundEnabled);

  const { placeSmartOrder, cancelAllOrders, closePosition } = useOpenAlgoREST();
  const exchange = getOptionExchange(underlying);

  const [slPrice, setSlPrice] = useState("");
  const [targetPrice, setTargetPrice] = useState("");
  const [status, setStatus] = useState<string | null>(null);
  const [confirmDialog, setConfirmDialog] = useState<{
    title: string;
    message: string;
    onConfirm: () => void;
  } | null>(null);

  /** Exit a percentage of all open positions */
  const partialExit = useCallback(
    async (percent: number) => {
      if (!canTrade()) return;

      const openPositions = positions.filter((p) => p.quantity !== 0);
      if (openPositions.length === 0) {
        setStatus("No open positions");
        setTimeout(() => setStatus(null), 2000);
        return;
      }

      setStatus(`Exiting ${percent}% of positions...`);

      for (const pos of openPositions) {
        const exitQty = roundToLot(
          Math.abs(pos.quantity) * (percent / 100),
          underlying,
        );
        if (exitQty <= 0) continue;

        // Reverse the position direction to exit
        const action = pos.quantity > 0 ? "SELL" : "BUY";

        try {
          await placeSmartOrder({
            symbol: pos.symbol,
            action,
            exchange: pos.exchange,
            priceType: "MARKET",
            product: pos.product,
            quantity: exitQty,
            positionSize: Math.abs(pos.quantity),
          });
          if (soundEnabled) playOrderPlaced();
        } catch (err) {
          console.error(`[QuickActions] Exit error for ${pos.symbol}:`, err);
          if (soundEnabled) playOrderRejected();
        }
      }

      setStatus(`${percent}% exit orders placed`);
      setTimeout(() => setStatus(null), 3000);
    },
    [canTrade, positions, underlying, placeSmartOrder, soundEnabled],
  );

  /** Close all positions (F6) */
  const handleCloseAll = useCallback(() => {
    const openPositions = positions.filter((p) => p.quantity !== 0);
    if (openPositions.length === 0) return;

    const doClose = async () => {
      setStatus("Closing all positions...");
      for (const pos of openPositions) {
        try {
          await closePosition(pos.symbol, pos.exchange, pos.product);
        } catch (err) {
          console.error(`[QuickActions] Close error for ${pos.symbol}:`, err);
        }
      }
      setStatus("All close orders placed");
      if (soundEnabled) playOrderPlaced();
      setTimeout(() => setStatus(null), 3000);
    };

    if (confirmCloseAll) {
      setConfirmDialog({
        title: "Close All Positions",
        message: `Close ${openPositions.length} open position(s)? This will square off everything.`,
        onConfirm: () => {
          setConfirmDialog(null);
          doClose();
        },
      });
    } else {
      doClose();
    }
  }, [positions, closePosition, confirmCloseAll, soundEnabled]);

  /** Cancel all pending orders (F7) */
  const handleCancelAll = useCallback(() => {
    const doCancelAll = async () => {
      setStatus("Cancelling all orders...");
      try {
        await cancelAllOrders();
        setStatus("All orders cancelled");
        if (soundEnabled) playOrderPlaced();
      } catch (err) {
        setStatus("Cancel error");
        if (soundEnabled) playOrderRejected();
      }
      setTimeout(() => setStatus(null), 3000);
    };

    if (confirmCancelAll) {
      setConfirmDialog({
        title: "Cancel All Orders",
        message: "Cancel ALL pending orders for Strilox strategy?",
        onConfirm: () => {
          setConfirmDialog(null);
          doCancelAll();
        },
      });
    } else {
      doCancelAll();
    }
  }, [cancelAllOrders, confirmCancelAll, soundEnabled]);

  const isActive = canTrade();

  return (
    <div className="bg-surface-1 border-t border-surface-3 px-3 py-2">
      <div className="flex items-center gap-2 flex-wrap">
        {/* Partial exit buttons */}
        <div className="flex items-center gap-1">
          <span className="text-xs text-text-secondary mr-1">Exit:</span>
          {[25, 50, 75, 100].map((pct) => (
            <button
              key={pct}
              onClick={() => partialExit(pct)}
              disabled={!isActive}
              className={`px-2.5 py-1 text-xs font-mono rounded transition-colors ${
                isActive
                  ? pct === 100
                    ? "bg-accent-red/20 text-accent-red hover:bg-accent-red/30"
                    : "bg-surface-2 text-text-secondary hover:bg-surface-3 hover:text-text-primary"
                  : "bg-surface-2 text-text-muted cursor-not-allowed"
              }`}
            >
              {pct}%
            </button>
          ))}
        </div>

        <div className="w-px h-5 bg-surface-3" />

        {/* Close all / Cancel all */}
        <button
          onClick={handleCloseAll}
          disabled={!tradingEnabled}
          className={`px-3 py-1 text-xs font-semibold rounded transition-colors ${
            tradingEnabled
              ? "bg-accent-red/20 text-accent-red hover:bg-accent-red/30"
              : "bg-surface-2 text-text-muted cursor-not-allowed"
          }`}
        >
          EXIT ALL (F6)
        </button>
        <button
          onClick={handleCancelAll}
          disabled={!tradingEnabled}
          className={`px-3 py-1 text-xs font-semibold rounded transition-colors ${
            tradingEnabled
              ? "bg-accent-orange/20 text-accent-orange hover:bg-accent-orange/30"
              : "bg-surface-2 text-text-muted cursor-not-allowed"
          }`}
        >
          CANCEL ALL (F7)
        </button>

        <div className="w-px h-5 bg-surface-3" />

        {/* SL / Target inputs */}
        <div className="flex items-center gap-1">
          <span className="text-[10px] text-text-muted">SL:</span>
          <input
            type="number"
            value={slPrice}
            onChange={(e) => setSlPrice(e.target.value)}
            placeholder="0.00"
            className="w-16 px-1.5 py-0.5 text-xs font-mono bg-surface-2 border border-surface-3 rounded text-text-primary text-right"
          />
        </div>
        <div className="flex items-center gap-1">
          <span className="text-[10px] text-text-muted">TGT:</span>
          <input
            type="number"
            value={targetPrice}
            onChange={(e) => setTargetPrice(e.target.value)}
            placeholder="0.00"
            className="w-16 px-1.5 py-0.5 text-xs font-mono bg-surface-2 border border-surface-3 rounded text-text-primary text-right"
          />
        </div>

        {/* Status message */}
        {status && (
          <span className="text-xs font-mono text-accent-yellow ml-auto">
            {status}
          </span>
        )}

        {/* Net P&L */}
        <div className="ml-auto flex items-center gap-2">
          <span className="text-[10px] text-text-muted">MTM:</span>
          <span
            className={`text-xs font-mono font-semibold ${
              totalMtm >= 0 ? "text-accent-green" : "text-accent-red"
            }`}
          >
            {formatINR(totalMtm, true)}
          </span>
        </div>
      </div>

      {confirmDialog && (
        <OrderConfirmDialog
          title={confirmDialog.title}
          message={confirmDialog.message}
          onConfirm={confirmDialog.onConfirm}
          onCancel={() => setConfirmDialog(null)}
        />
      )}
    </div>
  );
}
