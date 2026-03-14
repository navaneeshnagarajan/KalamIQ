/**
 * Core trading state — active symbol, strike, expiry, quantity, and trading mode.
 * This is the central store that drives the entire scalper UI.
 */

import { create } from "zustand";
import { CONFIG, isMarketOpen } from "../config";
import type { OptionType, Underlying } from "../types/market";
import type { ProductType } from "../types/order";
import { buildOptionSymbol, getStrikeStep, roundToStrike } from "../utils/symbols";
import { getLotSize, lotsToQty } from "../utils/formatting";

interface TradingState {
  /** Whether order placement is enabled (Space to toggle) */
  tradingEnabled: boolean;

  /** Current underlying index */
  underlying: Underlying;

  /** Current expiry in NSE format (e.g., "28MAR26") */
  expiry: string;

  /** Current ATM strike price */
  strike: number;

  /** Spot price of the underlying */
  spotPrice: number;

  /** Order quantity (in units, not lots) */
  quantity: number;

  /** Number of lots */
  lots: number;

  /** Product type for orders */
  product: ProductType;

  /** Currently focused chart panel */
  focusedPanel: "ce" | "spot" | "pe";

  /** Current CE option symbol */
  ceSymbol: string;

  /** Current PE option symbol */
  peSymbol: string;

  /** CE LTP */
  ceLtp: number;

  /** PE LTP */
  peLtp: number;

  /** Daily realized P&L — used for loss limit check */
  dailyPnl: number;

  /** Whether daily loss limit has been breached */
  lossLimitBreached: boolean;

  // ─── Actions ─────────────────────────────────────────────────────────

  toggleTrading: () => void;
  setUnderlying: (underlying: Underlying) => void;
  setExpiry: (expiry: string) => void;
  setStrike: (strike: number) => void;
  moveStrike: (direction: "up" | "down") => void;
  setSpotPrice: (price: number) => void;
  setQuantity: (qty: number) => void;
  setLots: (lots: number) => void;
  setProduct: (product: ProductType) => void;
  setFocusedPanel: (panel: "ce" | "spot" | "pe") => void;
  cycleFocusedPanel: () => void;
  setCeLtp: (ltp: number) => void;
  setPeLtp: (ltp: number) => void;
  updateDailyPnl: (pnl: number) => void;
  canTrade: () => boolean;
  resetDaily: () => void;
}

function buildSymbols(underlying: string, expiry: string, strike: number) {
  return {
    ceSymbol: buildOptionSymbol(underlying, expiry, strike, "CE"),
    peSymbol: buildOptionSymbol(underlying, expiry, strike, "PE"),
  };
}

export const useTradingStore = create<TradingState>((set, get) => {
  const defaultUnderlying = CONFIG.DEFAULT_UNDERLYING as Underlying;
  const defaultExpiry = "28MAR26"; // Will be updated from API
  const defaultStrike = 23500; // Will be updated from spot price
  const defaultLots = 1;
  const defaultQty = CONFIG.DEFAULT_QTY;
  const initialSymbols = buildSymbols(defaultUnderlying, defaultExpiry, defaultStrike);

  return {
    tradingEnabled: false, // Always starts disabled
    underlying: defaultUnderlying,
    expiry: defaultExpiry,
    strike: defaultStrike,
    spotPrice: 0,
    quantity: defaultQty,
    lots: defaultLots,
    product: "MIS",
    focusedPanel: "spot",
    ceSymbol: initialSymbols.ceSymbol,
    peSymbol: initialSymbols.peSymbol,
    ceLtp: 0,
    peLtp: 0,
    dailyPnl: 0,
    lossLimitBreached: false,

    toggleTrading: () => {
      set((state) => {
        if (state.lossLimitBreached) return state; // Can't re-enable after loss limit
        return { tradingEnabled: !state.tradingEnabled };
      });
    },

    setUnderlying: (underlying) => {
      set((state) => {
        const lotSize = getLotSize(underlying);
        const qty = lotsToQty(state.lots, underlying);
        const strike = roundToStrike(state.spotPrice || state.strike, underlying);
        const syms = buildSymbols(underlying, state.expiry, strike);
        return { underlying, quantity: qty, strike, ...syms };
      });
    },

    setExpiry: (expiry) => {
      set((state) => {
        const syms = buildSymbols(state.underlying, expiry, state.strike);
        return { expiry, ...syms };
      });
    },

    setStrike: (strike) => {
      set((state) => {
        const syms = buildSymbols(state.underlying, state.expiry, strike);
        return { strike, ...syms };
      });
    },

    moveStrike: (direction) => {
      set((state) => {
        const step = getStrikeStep(state.underlying);
        const newStrike = direction === "up" ? state.strike + step : state.strike - step;
        const syms = buildSymbols(state.underlying, state.expiry, newStrike);
        return { strike: newStrike, ...syms };
      });
    },

    setSpotPrice: (price) => {
      set((state) => {
        // Auto-adjust strike to ATM if it's the first spot price update
        if (state.spotPrice === 0) {
          const strike = roundToStrike(price, state.underlying);
          const syms = buildSymbols(state.underlying, state.expiry, strike);
          return { spotPrice: price, strike, ...syms };
        }
        return { spotPrice: price };
      });
    },

    setQuantity: (qty) => {
      const clamped = Math.min(Math.max(0, qty), CONFIG.MAX_QTY);
      const underlying = get().underlying;
      const lotSize = getLotSize(underlying);
      const lots = Math.round(clamped / lotSize);
      set({ quantity: clamped, lots });
    },

    setLots: (lots) => {
      const underlying = get().underlying;
      const qty = lotsToQty(lots, underlying);
      const clamped = Math.min(qty, CONFIG.MAX_QTY);
      const actualLots = Math.round(clamped / getLotSize(underlying));
      set({ lots: actualLots, quantity: clamped });
    },

    setProduct: (product) => set({ product }),

    setFocusedPanel: (panel) => set({ focusedPanel: panel }),

    cycleFocusedPanel: () => {
      set((state) => {
        const order: Array<"ce" | "spot" | "pe"> = ["ce", "spot", "pe"];
        const idx = order.indexOf(state.focusedPanel);
        const next = order[(idx + 1) % order.length]!;
        return { focusedPanel: next };
      });
    },

    setCeLtp: (ltp) => set({ ceLtp: ltp }),
    setPeLtp: (ltp) => set({ peLtp: ltp }),

    updateDailyPnl: (pnl) => {
      set((state) => {
        const breached = pnl <= -CONFIG.DAILY_LOSS_LIMIT;
        return {
          dailyPnl: pnl,
          lossLimitBreached: breached,
          // Auto-disable trading when loss limit is breached
          tradingEnabled: breached ? false : state.tradingEnabled,
        };
      });
    },

    canTrade: () => {
      const state = get();
      return (
        state.tradingEnabled &&
        !state.lossLimitBreached &&
        isMarketOpen() &&
        state.quantity > 0 &&
        state.quantity <= CONFIG.MAX_QTY &&
        CONFIG.OPENALGO_API_KEY !== ""
      );
    },

    resetDaily: () => {
      set({ dailyPnl: 0, lossLimitBreached: false, tradingEnabled: false });
    },
  };
});
