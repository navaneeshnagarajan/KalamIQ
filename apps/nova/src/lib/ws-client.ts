/**
 * WebSocket connection manager for live market data.
 *
 * Features:
 * - Auto-reconnect with exponential backoff
 * - Subscription management (subscribe/unsubscribe symbols)
 * - Message parsing and callback dispatch
 * - Connection state tracking
 */

export type WsState = "connecting" | "connected" | "disconnected" | "reconnecting";

export type TickMessage = {
  type: "tick" | "snapshot";
  symbol: string;
  ltp: number;
  change?: number;
  change_percent?: number;
  volume?: number;
  oi?: number;
  timestamp?: string;
};

type MessageHandler = (msg: TickMessage) => void;
type StateHandler = (state: WsState) => void;

const WS_URL = `${window.location.protocol === "https:" ? "wss:" : "ws:"}//${window.location.host}/ws/market`;
const MAX_RECONNECT_DELAY = 30_000;
const BASE_RECONNECT_DELAY = 1_000;

class WsClient {
  private ws: WebSocket | null = null;
  private state: WsState = "disconnected";
  private messageHandlers = new Set<MessageHandler>();
  private stateHandlers = new Set<StateHandler>();
  private subscribedSymbols = new Set<string>();
  private reconnectAttempt = 0;
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;

  connect(): void {
    if (this.ws?.readyState === WebSocket.OPEN) return;

    this.setState("connecting");
    this.ws = new WebSocket(WS_URL);

    this.ws.onopen = () => {
      this.setState("connected");
      this.reconnectAttempt = 0;
      // Re-subscribe to all symbols after reconnect
      if (this.subscribedSymbols.size > 0) {
        this.send({
          action: "subscribe",
          symbols: Array.from(this.subscribedSymbols),
        });
      }
    };

    this.ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data as string) as TickMessage;
        this.messageHandlers.forEach((handler) => handler(msg));
      } catch {
        // Ignore malformed messages
      }
    };

    this.ws.onclose = () => {
      this.setState("disconnected");
      this.scheduleReconnect();
    };

    this.ws.onerror = () => {
      // onclose will fire after this
    };
  }

  disconnect(): void {
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    this.ws?.close();
    this.ws = null;
    this.setState("disconnected");
  }

  subscribe(symbols: string[]): void {
    symbols.forEach((s) => this.subscribedSymbols.add(s));
    this.send({ action: "subscribe", symbols });
  }

  unsubscribe(symbols: string[]): void {
    symbols.forEach((s) => this.subscribedSymbols.delete(s));
    this.send({ action: "unsubscribe", symbols });
  }

  onMessage(handler: MessageHandler): () => void {
    this.messageHandlers.add(handler);
    return () => this.messageHandlers.delete(handler);
  }

  onStateChange(handler: StateHandler): () => void {
    this.stateHandlers.add(handler);
    return () => this.stateHandlers.delete(handler);
  }

  getState(): WsState {
    return this.state;
  }

  private send(data: unknown): void {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(data));
    }
  }

  private setState(state: WsState): void {
    this.state = state;
    this.stateHandlers.forEach((handler) => handler(state));
  }

  private scheduleReconnect(): void {
    this.setState("reconnecting");
    const delay = Math.min(
      BASE_RECONNECT_DELAY * Math.pow(2, this.reconnectAttempt),
      MAX_RECONNECT_DELAY
    );
    this.reconnectAttempt++;
    this.reconnectTimer = setTimeout(() => this.connect(), delay);
  }
}

// Singleton — one WS connection shared across the entire app
export const wsClient = new WsClient();
