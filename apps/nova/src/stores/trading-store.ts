import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { OrderSide, OrderType } from "@/lib/types";

interface PriceEntry {
  ltp: number;
  change: number;
  changePercent: number;
  timestamp: string;
  /** Previous ltp for flash animation direction */
  prevLtp: number;
}

interface OrderFormState {
  symbol: string;
  side: OrderSide;
  quantity: number;
  orderType: OrderType;
  price: number;
  triggerPrice: number;
}

interface TradingState {
  // Active symbol & selections
  activeSymbol: string;
  activeExpiry: string;
  setActiveSymbol: (symbol: string) => void;
  setActiveExpiry: (expiry: string) => void;

  // Watchlist
  watchlist: string[];
  addToWatchlist: (symbol: string) => void;
  removeFromWatchlist: (symbol: string) => void;

  // Live prices cache (updated by WebSocket)
  prices: Record<string, PriceEntry>;
  updatePrice: (symbol: string, ltp: number, change: number, changePercent: number) => void;

  // Order form
  orderForm: OrderFormState;
  setOrderForm: (updates: Partial<OrderFormState>) => void;
  resetOrderForm: () => void;

  // Broker connection state
  brokerStatus: "connected" | "degraded" | "disconnected";
  setBrokerStatus: (status: "connected" | "degraded" | "disconnected") => void;
}

const DEFAULT_ORDER_FORM: OrderFormState = {
  symbol: "",
  side: "BUY",
  quantity: 0,
  orderType: "MARKET",
  price: 0,
  triggerPrice: 0,
};

export const useTradingStore = create<TradingState>()(
  persist(
    (set) => ({
      // Symbol
      activeSymbol: "NIFTY",
      activeExpiry: "",
      setActiveSymbol: (symbol) => set({ activeSymbol: symbol }),
      setActiveExpiry: (expiry) => set({ activeExpiry: expiry }),

      // Watchlist
      watchlist: ["NIFTY", "BANKNIFTY", "FINNIFTY"],
      addToWatchlist: (symbol) =>
        set((s) => ({
          watchlist: s.watchlist.includes(symbol)
            ? s.watchlist
            : [...s.watchlist, symbol],
        })),
      removeFromWatchlist: (symbol) =>
        set((s) => ({
          watchlist: s.watchlist.filter((sym) => sym !== symbol),
        })),

      // Prices
      prices: {},
      updatePrice: (symbol, ltp, change, changePercent) =>
        set((s) => ({
          prices: {
            ...s.prices,
            [symbol]: {
              ltp,
              change,
              changePercent,
              timestamp: new Date().toISOString(),
              prevLtp: s.prices[symbol]?.ltp ?? ltp,
            },
          },
        })),

      // Order form
      orderForm: { ...DEFAULT_ORDER_FORM },
      setOrderForm: (updates) =>
        set((s) => ({ orderForm: { ...s.orderForm, ...updates } })),
      resetOrderForm: () => set({ orderForm: { ...DEFAULT_ORDER_FORM } }),

      // Broker status
      brokerStatus: "disconnected",
      setBrokerStatus: (status) => set({ brokerStatus: status }),
    }),
    {
      name: "kalamiq-trading",
      partialize: (s) => ({
        activeSymbol: s.activeSymbol,
        watchlist: s.watchlist,
      }),
    }
  )
);
