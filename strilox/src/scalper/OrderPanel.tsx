/**
 * Order execution panel — Buy/Sell CE/PE buttons, qty selector, product toggle.
 */

import { useCallback, useState } from "react";
import { useTradingStore } from "../store/tradingStore";
import { usePositionStore } from "../store/positionStore";
import { useSettingsStore } from "../store/settingsStore";
import { useOpenAlgoREST } from "../hooks/useOpenAlgoREST";
import { CONFIG, isMarketOpen } from "../config";
import { getOptionExchange } from "../utils/symbols";
import { formatINRDecimal, getLotSize, qtyToLots } from "../utils/formatting";
import { playOrderPlaced, playOrderRejected } from "../utils/sound";
import { OrderConfirmDialog } from "./OrderConfirmDialog";

export function OrderPanel() {
  const tradingEnabled = useTradingStore((s) => s.tradingEnabled);
  const underlying = useTradingStore((s) => s.underlying);
  const ceSymbol = useTradingStore((s) => s.ceSymbol);
  const peSymbol = useTradingStore((s) => s.peSymbol);
  const strike = useTradingStore((s) => s.strike);
  const quantity = useTradingStore((s) => s.quantity);
  const lots = useTradingStore((s) => s.lots);
  const product = useTradingStore((s) => s.product);
  const ceLtp = useTradingStore((s) => s.ceLtp);
  const peLtp = useTradingStore((s) => s.peLtp);
  const canTrade = useTradingStore((s) => s.canTrade);
  const setLots = useTradingStore((s) => s.setLots);
  const setProduct = useTradingStore((s) => s.setProduct);
  const moveStrike = useTradingStore((s) => s.moveStrike);

  const confirmLargeOrders = useSettingsStore((s) => s.confirmLargeOrders);
  const largeOrderThreshold = useSettingsStore((s) => s.largeOrderThreshold);
  const soundEnabled = useSettingsStore((s) => s.soundEnabled);

  const { placeSmartOrder } = useOpenAlgoREST();
  const getPositionBySymbol = usePositionStore((s) => s.getPositionBySymbol);

  const [confirmDialog, setConfirmDialog] = useState<{
    title: string;
    message: string;
    onConfirm: () => void;
  } | null>(null);
  const [orderStatus, setOrderStatus] = useState<string | null>(null);

  const exchange = getOptionExchange(underlying);
  const lotSize = getLotSize(underlying);

  const executeOrder = useCallback(
    async (symbol: string, action: "BUY" | "SELL", optionType: "CE" | "PE") => {
      if (!canTrade()) {
        const reasons: string[] = [];
        if (!tradingEnabled) reasons.push("Trading is disabled (press Space)");
        if (!isMarketOpen()) reasons.push("Market is closed");
        if (quantity <= 0) reasons.push("Quantity is zero");
        if (!CONFIG.OPENALGO_API_KEY) reasons.push("API key not set");
        setOrderStatus(`Blocked: ${reasons.join(", ")}`);
        if (soundEnabled) playOrderRejected();
        return;
      }

      const position = getPositionBySymbol(symbol);
      const positionSize = position ? Math.abs(position.quantity) : 0;

      const doPlace = async () => {
        try {
          setOrderStatus(`Placing ${action} ${optionType} ${strike}...`);
          const resp = await placeSmartOrder({
            symbol,
            action,
            exchange,
            priceType: "MARKET",
            product,
            quantity,
            positionSize,
          });

          if (resp.status === "success") {
            setOrderStatus(`${action} ${optionType} placed: ${resp.orderid ?? "OK"}`);
            if (soundEnabled) playOrderPlaced();
          } else {
            setOrderStatus(`Failed: ${resp.message ?? "Unknown error"}`);
            if (soundEnabled) playOrderRejected();
          }
        } catch (err) {
          setOrderStatus(`Error: ${err instanceof Error ? err.message : "Network error"}`);
          if (soundEnabled) playOrderRejected();
        }

        // Clear status after 3s
        setTimeout(() => setOrderStatus(null), 3000);
      };

      // Large order confirmation
      if (confirmLargeOrders && lots >= largeOrderThreshold) {
        setConfirmDialog({
          title: `Large Order: ${action} ${optionType}`,
          message: `You are about to ${action} ${lots} lots (${quantity} qty) of ${symbol} at MARKET. Continue?`,
          onConfirm: () => {
            setConfirmDialog(null);
            doPlace();
          },
        });
        return;
      }

      doPlace();
    },
    [
      canTrade, tradingEnabled, quantity, lots, product, exchange, strike,
      placeSmartOrder, getPositionBySymbol, confirmLargeOrders, largeOrderThreshold,
      soundEnabled,
    ],
  );

  const buyCE = useCallback(() => executeOrder(ceSymbol, "BUY", "CE"), [executeOrder, ceSymbol]);
  const sellCE = useCallback(() => executeOrder(ceSymbol, "SELL", "CE"), [executeOrder, ceSymbol]);
  const buyPE = useCallback(() => executeOrder(peSymbol, "BUY", "PE"), [executeOrder, peSymbol]);
  const sellPE = useCallback(() => executeOrder(peSymbol, "SELL", "PE"), [executeOrder, peSymbol]);

  const isActive = canTrade();

  return (
    <div className="bg-surface-1 border-t border-surface-3 px-3 py-2">
      {/* Strike + Qty row */}
      <div className="flex items-center gap-3 mb-2">
        {/* Strike navigation */}
        <div className="flex items-center gap-1">
          <span className="text-xs text-text-secondary">Strike:</span>
          <button
            onClick={() => moveStrike("down")}
            className="px-1.5 py-0.5 text-xs bg-surface-2 hover:bg-surface-3 rounded text-text-primary"
          >
            -
          </button>
          <span className="text-sm font-mono font-semibold text-text-primary w-16 text-center">
            {strike}
          </span>
          <button
            onClick={() => moveStrike("up")}
            className="px-1.5 py-0.5 text-xs bg-surface-2 hover:bg-surface-3 rounded text-text-primary"
          >
            +
          </button>
        </div>

        {/* Lot selector */}
        <div className="flex items-center gap-1">
          <span className="text-xs text-text-secondary">Qty:</span>
          {[1, 2, 3, 5].map((l) => (
            <button
              key={l}
              onClick={() => setLots(l)}
              className={`px-2 py-0.5 text-xs font-mono rounded transition-colors ${
                lots === l
                  ? "bg-accent-blue text-white"
                  : "bg-surface-2 text-text-secondary hover:bg-surface-3"
              }`}
            >
              {l}
            </button>
          ))}
          <input
            type="number"
            min={1}
            max={Math.floor(CONFIG.MAX_QTY / lotSize)}
            value={lots}
            onChange={(e) => setLots(Number(e.target.value) || 1)}
            className="w-12 px-1.5 py-0.5 text-xs font-mono bg-surface-2 border border-surface-3 rounded text-text-primary text-center"
          />
          <span className="text-[10px] text-text-muted">
            ({quantity} qty)
          </span>
        </div>

        {/* Product toggle */}
        <div className="flex items-center gap-1">
          {(["MIS", "NRML"] as const).map((p) => (
            <button
              key={p}
              onClick={() => setProduct(p)}
              className={`px-2 py-0.5 text-xs rounded transition-colors ${
                product === p
                  ? "bg-accent-yellow/20 text-accent-yellow font-semibold"
                  : "bg-surface-2 text-text-muted hover:text-text-secondary"
              }`}
            >
              {p}
            </button>
          ))}
        </div>

        {/* Order status */}
        {orderStatus && (
          <span className="text-xs font-mono text-accent-yellow ml-auto truncate max-w-xs">
            {orderStatus}
          </span>
        )}
      </div>

      {/* Buy/Sell buttons row */}
      <div className="flex items-center gap-2">
        {/* CE buttons */}
        <div className="flex items-center gap-1">
          <button
            onClick={buyCE}
            disabled={!isActive}
            className={`px-4 py-1.5 text-xs font-semibold rounded transition-all ${
              isActive
                ? "bg-accent-green/20 text-accent-green hover:bg-accent-green/30 active:bg-accent-green/40"
                : "bg-surface-2 text-text-muted cursor-not-allowed"
            }`}
          >
            BUY CE
          </button>
          <button
            onClick={sellCE}
            disabled={!isActive}
            className={`px-4 py-1.5 text-xs font-semibold rounded transition-all ${
              isActive
                ? "bg-accent-red/20 text-accent-red hover:bg-accent-red/30 active:bg-accent-red/40"
                : "bg-surface-2 text-text-muted cursor-not-allowed"
            }`}
          >
            SELL CE
          </button>
          {ceLtp > 0 && (
            <span className="text-xs font-mono text-text-secondary ml-1">
              {formatINRDecimal(ceLtp)}
            </span>
          )}
        </div>

        <div className="w-px h-6 bg-surface-3 mx-2" />

        {/* PE buttons */}
        <div className="flex items-center gap-1">
          <button
            onClick={buyPE}
            disabled={!isActive}
            className={`px-4 py-1.5 text-xs font-semibold rounded transition-all ${
              isActive
                ? "bg-accent-green/20 text-accent-green hover:bg-accent-green/30 active:bg-accent-green/40"
                : "bg-surface-2 text-text-muted cursor-not-allowed"
            }`}
          >
            BUY PE
          </button>
          <button
            onClick={sellPE}
            disabled={!isActive}
            className={`px-4 py-1.5 text-xs font-semibold rounded transition-all ${
              isActive
                ? "bg-accent-red/20 text-accent-red hover:bg-accent-red/30 active:bg-accent-red/40"
                : "bg-surface-2 text-text-muted cursor-not-allowed"
            }`}
          >
            SELL PE
          </button>
          {peLtp > 0 && (
            <span className="text-xs font-mono text-text-secondary ml-1">
              {formatINRDecimal(peLtp)}
            </span>
          )}
        </div>
      </div>

      {/* Confirmation dialog */}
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
