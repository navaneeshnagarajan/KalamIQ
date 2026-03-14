/**
 * WebSocket subscription manager for OpenAlgo.
 * Supports three modes: 1=LTP, 2=Quote, 3=Depth.
 * Auto-reconnects on disconnect.
 */

import { useCallback, useEffect, useRef } from "react";
import { CONFIG } from "../config";
import type { WSMode, WSTick, WSSubscribeMessage } from "../types/openalgo";
import { playConnected, playDisconnected } from "../utils/sound";
import { useSettingsStore } from "../store/settingsStore";

type TickHandler = (tick: WSTick) => void;

interface WSState {
  ws: WebSocket | null;
  connected: boolean;
  subscriptions: Map<string, WSMode>;
  handlers: Set<TickHandler>;
  reconnectTimer: ReturnType<typeof setTimeout> | null;
  reconnectAttempts: number;
}

const MAX_RECONNECT_ATTEMPTS = 10;
const RECONNECT_DELAYS = [1000, 2000, 4000, 8000, 16000]; // Exponential backoff

/** Singleton WebSocket state (shared across all hook instances) */
const wsState: WSState = {
  ws: null,
  connected: false,
  subscriptions: new Map(),
  handlers: new Set(),
  reconnectTimer: null,
  reconnectAttempts: 0,
};

function getReconnectDelay(): number {
  const idx = Math.min(wsState.reconnectAttempts, RECONNECT_DELAYS.length - 1);
  return RECONNECT_DELAYS[idx]!;
}

function connect(): void {
  if (wsState.ws?.readyState === WebSocket.OPEN || wsState.ws?.readyState === WebSocket.CONNECTING) {
    return;
  }

  try {
    const ws = new WebSocket(CONFIG.OPENALGO_WS_URL);

    ws.onopen = () => {
      wsState.connected = true;
      wsState.reconnectAttempts = 0;

      const soundEnabled = useSettingsStore.getState().soundEnabled;
      if (soundEnabled) playConnected();

      // Re-subscribe to all active subscriptions
      resubscribeAll();
    };

    ws.onmessage = (event: MessageEvent) => {
      try {
        const data = JSON.parse(String(event.data));

        // Handle tick data
        if (data.symbol) {
          const tick: WSTick = {
            symbol: data.symbol,
            ltp: Number(data.ltp ?? data.last_price ?? 0),
            open: data.open != null ? Number(data.open) : undefined,
            high: data.high != null ? Number(data.high) : undefined,
            low: data.low != null ? Number(data.low) : undefined,
            close: data.close != null ? Number(data.close) : undefined,
            volume: data.volume != null ? Number(data.volume) : undefined,
            oi: data.oi != null ? Number(data.oi) : undefined,
            change: data.change != null ? Number(data.change) : undefined,
            change_percent: data.change_percent != null ? Number(data.change_percent) : undefined,
            timestamp: data.timestamp != null ? Number(data.timestamp) : undefined,
            buy_depth: data.buy_depth,
            sell_depth: data.sell_depth,
          };

          // Notify all handlers
          wsState.handlers.forEach((handler) => {
            try {
              handler(tick);
            } catch (err) {
              console.error("[Strilox WS] Handler error:", err);
            }
          });
        }
      } catch {
        // Ignore parse errors for non-JSON messages
      }
    };

    ws.onclose = () => {
      wsState.connected = false;
      wsState.ws = null;

      const soundEnabled = useSettingsStore.getState().soundEnabled;
      if (soundEnabled) playDisconnected();

      // Auto-reconnect
      if (wsState.reconnectAttempts < MAX_RECONNECT_ATTEMPTS) {
        const delay = getReconnectDelay();
        wsState.reconnectTimer = setTimeout(() => {
          wsState.reconnectAttempts++;
          connect();
        }, delay);
      }
    };

    ws.onerror = () => {
      // Error is followed by close event, so reconnect is handled there
    };

    wsState.ws = ws;
  } catch (err) {
    console.error("[Strilox WS] Connection error:", err);
  }
}

function disconnect(): void {
  if (wsState.reconnectTimer) {
    clearTimeout(wsState.reconnectTimer);
    wsState.reconnectTimer = null;
  }
  if (wsState.ws) {
    wsState.ws.close();
    wsState.ws = null;
  }
  wsState.connected = false;
  wsState.reconnectAttempts = MAX_RECONNECT_ATTEMPTS; // Prevent auto-reconnect
}

function sendMessage(msg: WSSubscribeMessage): void {
  if (wsState.ws?.readyState === WebSocket.OPEN) {
    wsState.ws.send(JSON.stringify(msg));
  }
}

function resubscribeAll(): void {
  // Group subscriptions by mode
  const byMode = new Map<WSMode, string[]>();
  wsState.subscriptions.forEach((mode, symbol) => {
    const existing = byMode.get(mode) ?? [];
    existing.push(symbol);
    byMode.set(mode, existing);
  });

  byMode.forEach((symbols, mode) => {
    sendMessage({ action: "subscribe", symbols, mode });
  });
}

export function useOpenAlgoWS() {
  const handlerRef = useRef<TickHandler | null>(null);

  /** Connect to WebSocket (idempotent) */
  const connectWS = useCallback(() => {
    connect();
  }, []);

  /** Disconnect from WebSocket */
  const disconnectWS = useCallback(() => {
    disconnect();
  }, []);

  /** Subscribe to symbols in a given mode */
  const subscribe = useCallback((symbols: string[], mode: WSMode) => {
    symbols.forEach((s) => wsState.subscriptions.set(s, mode));
    sendMessage({ action: "subscribe", symbols, mode });
  }, []);

  /** Unsubscribe from symbols */
  const unsubscribe = useCallback((symbols: string[], mode: WSMode) => {
    symbols.forEach((s) => wsState.subscriptions.delete(s));
    sendMessage({ action: "unsubscribe", symbols, mode });
  }, []);

  /** Register a tick handler */
  const onTick = useCallback((handler: TickHandler) => {
    // Remove previous handler from this hook instance
    if (handlerRef.current) {
      wsState.handlers.delete(handlerRef.current);
    }
    handlerRef.current = handler;
    wsState.handlers.add(handler);
  }, []);

  /** Check if connected */
  const isConnected = useCallback(() => wsState.connected, []);

  // Cleanup handler on unmount
  useEffect(() => {
    return () => {
      if (handlerRef.current) {
        wsState.handlers.delete(handlerRef.current);
        handlerRef.current = null;
      }
    };
  }, []);

  return {
    connectWS,
    disconnectWS,
    subscribe,
    unsubscribe,
    onTick,
    isConnected,
  };
}
