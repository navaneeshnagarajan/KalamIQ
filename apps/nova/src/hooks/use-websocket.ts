import { useEffect, useRef, useState } from "react";
import { wsClient, type WsState, type TickMessage } from "@/lib/ws-client";
import { useTradingStore } from "@/stores/trading-store";

/**
 * Hook that manages the WebSocket lifecycle.
 * Mount this once at the app root (e.g., in AppShell).
 * Connects on mount, disconnects on unmount.
 * Routes incoming ticks to the trading store.
 */
export function useWebSocket() {
  const [wsState, setWsState] = useState<WsState>("disconnected");
  const updatePrice = useTradingStore((s) => s.updatePrice);

  useEffect(() => {
    wsClient.connect();

    const unsubState = wsClient.onStateChange((state) => {
      setWsState(state);
    });

    const unsubMsg = wsClient.onMessage((msg: TickMessage) => {
      if (msg.type === "tick" || msg.type === "snapshot") {
        updatePrice(
          msg.symbol,
          msg.ltp,
          msg.change ?? 0,
          msg.change_percent ?? 0
        );
      }
    });

    return () => {
      unsubState();
      unsubMsg();
      wsClient.disconnect();
    };
  }, [updatePrice]);

  return { wsState };
}

/**
 * Hook to subscribe to specific symbols via WebSocket.
 * Automatically subscribes on mount and unsubscribes on unmount.
 */
export function useSubscribe(symbols: string[]) {
  const prevSymbols = useRef<string[]>([]);

  useEffect(() => {
    const toSubscribe = symbols.filter(
      (s) => !prevSymbols.current.includes(s)
    );
    const toUnsubscribe = prevSymbols.current.filter(
      (s) => !symbols.includes(s)
    );

    if (toSubscribe.length > 0) wsClient.subscribe(toSubscribe);
    if (toUnsubscribe.length > 0) wsClient.unsubscribe(toUnsubscribe);

    prevSymbols.current = [...symbols];

    return () => {
      if (symbols.length > 0) wsClient.unsubscribe(symbols);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [symbols.join(",")]);
}
