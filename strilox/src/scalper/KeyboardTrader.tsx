/**
 * Keyboard shortcut handler component.
 * Wires keyboard events to trading actions.
 * Renders nothing — purely a side-effect component.
 */

import { useCallback, useState } from "react";
import { useKeyboardShortcuts } from "../hooks/useKeyboardShortcuts";
import { useOpenAlgoREST } from "../hooks/useOpenAlgoREST";
import { useTradingStore } from "../store/tradingStore";
import { usePositionStore } from "../store/positionStore";
import { useSettingsStore } from "../store/settingsStore";
import { CONFIG, isMarketOpen } from "../config";
import { getOptionExchange } from "../utils/symbols";
import { roundToLot } from "../utils/formatting";
import { playOrderPlaced, playOrderRejected } from "../utils/sound";
import { OrderConfirmDialog } from "./OrderConfirmDialog";

export function KeyboardTrader() {
  const { placeSmartOrder, cancelAllOrders, closePosition } = useOpenAlgoREST();

  const [confirmDialog, setConfirmDialog] = useState<{
    title: string;
    message: string;
    onConfirm: () => void;
  } | null>(null);

  const executeOrder = useCallback(
    async (symbol: string, action: "BUY" | "SELL") => {
      const state = useTradingStore.getState();
      const settings = useSettingsStore.getState();

      if (!state.canTrade()) {
        if (settings.soundEnabled) playOrderRejected();
        return;
      }

      const exchange = getOptionExchange(state.underlying);
      const position = usePositionStore.getState().getPositionBySymbol(symbol);
      const positionSize = position ? Math.abs(position.quantity) : 0;

      try {
        const resp = await placeSmartOrder({
          symbol,
          action,
          exchange,
          priceType: "MARKET",
          product: state.product,
          quantity: state.quantity,
          positionSize,
        });

        if (resp.status === "success" && settings.soundEnabled) {
          playOrderPlaced();
        } else if (resp.status !== "success" && settings.soundEnabled) {
          playOrderRejected();
        }
      } catch {
        if (settings.soundEnabled) playOrderRejected();
      }
    },
    [placeSmartOrder],
  );

  const handlePartialExit = useCallback(
    async (percent: number) => {
      const state = useTradingStore.getState();
      if (!state.canTrade()) return;

      const positions = usePositionStore.getState().positions;
      const openPositions = positions.filter((p) => p.quantity !== 0);

      for (const pos of openPositions) {
        const exitQty = roundToLot(
          Math.abs(pos.quantity) * (percent / 100),
          state.underlying,
        );
        if (exitQty <= 0) continue;

        const action = pos.quantity > 0 ? "SELL" : "BUY";
        try {
          await placeSmartOrder({
            symbol: pos.symbol,
            action: action as "BUY" | "SELL",
            exchange: pos.exchange,
            priceType: "MARKET",
            product: pos.product,
            quantity: exitQty,
            positionSize: Math.abs(pos.quantity),
          });
        } catch {
          // Continue with remaining positions
        }
      }
    },
    [placeSmartOrder],
  );

  const handleCloseAll = useCallback(() => {
    const settings = useSettingsStore.getState();
    const positions = usePositionStore.getState().positions;
    const openPositions = positions.filter((p) => p.quantity !== 0);
    if (openPositions.length === 0) return;

    const doClose = async () => {
      for (const pos of openPositions) {
        try {
          await closePosition(pos.symbol, pos.exchange, pos.product);
        } catch {
          // Continue
        }
      }
      if (settings.soundEnabled) playOrderPlaced();
    };

    if (settings.confirmCloseAll) {
      setConfirmDialog({
        title: "Close All Positions (F6)",
        message: `Close ${openPositions.length} open position(s)?`,
        onConfirm: () => {
          setConfirmDialog(null);
          doClose();
        },
      });
    } else {
      doClose();
    }
  }, [closePosition]);

  const handleCancelAll = useCallback(() => {
    const settings = useSettingsStore.getState();

    const doCancel = async () => {
      try {
        await cancelAllOrders();
        if (settings.soundEnabled) playOrderPlaced();
      } catch {
        if (settings.soundEnabled) playOrderRejected();
      }
    };

    if (settings.confirmCancelAll) {
      setConfirmDialog({
        title: "Cancel All Orders (F7)",
        message: "Cancel ALL pending Strilox orders?",
        onConfirm: () => {
          setConfirmDialog(null);
          doCancel();
        },
      });
    } else {
      doCancel();
    }
  }, [cancelAllOrders]);

  useKeyboardShortcuts({
    onBuyCE: () => {
      const { ceSymbol } = useTradingStore.getState();
      executeOrder(ceSymbol, "BUY");
    },
    onSellCE: () => {
      const { ceSymbol } = useTradingStore.getState();
      executeOrder(ceSymbol, "SELL");
    },
    onBuyPE: () => {
      const { peSymbol } = useTradingStore.getState();
      executeOrder(peSymbol, "BUY");
    },
    onSellPE: () => {
      const { peSymbol } = useTradingStore.getState();
      executeOrder(peSymbol, "SELL");
    },
    onCloseAll: handleCloseAll,
    onCancelAll: handleCancelAll,
    onPartialExit: handlePartialExit,
    onEscape: () => setConfirmDialog(null),
  });

  // Render only the confirm dialog (invisible otherwise)
  return confirmDialog ? (
    <OrderConfirmDialog
      title={confirmDialog.title}
      message={confirmDialog.message}
      onConfirm={confirmDialog.onConfirm}
      onCancel={() => setConfirmDialog(null)}
    />
  ) : null;
}
