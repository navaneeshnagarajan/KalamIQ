/**
 * Position and order book state.
 * Updated via polling from usePositions hook.
 */

import { create } from "zustand";
import type { Order, Position, Trade, Funds } from "../types/order";

interface PositionState {
  /** Open positions */
  positions: Position[];

  /** Today's orders */
  orders: Order[];

  /** Executed trades */
  trades: Trade[];

  /** Fund/margin data */
  funds: Funds | null;

  /** Total MTM (unrealized) P&L across all positions */
  totalMtm: number;

  /** Total realized P&L for the day */
  totalRealized: number;

  /** Net P&L (realized + unrealized) */
  netPnl: number;

  /** Number of open positions */
  openPositionCount: number;

  /** Number of pending orders */
  pendingOrderCount: number;

  /** Loading states */
  loadingPositions: boolean;
  loadingOrders: boolean;
  loadingTrades: boolean;
  loadingFunds: boolean;

  /** Last update timestamps */
  lastPositionUpdate: number;
  lastOrderUpdate: number;
  lastTradeUpdate: number;
  lastFundUpdate: number;

  // ─── Actions ─────────────────────────────────────────────────────────

  setPositions: (positions: Position[]) => void;
  setOrders: (orders: Order[]) => void;
  setTrades: (trades: Trade[]) => void;
  setFunds: (funds: Funds) => void;
  updatePositionLtp: (symbol: string, ltp: number) => void;
  setLoadingPositions: (loading: boolean) => void;
  setLoadingOrders: (loading: boolean) => void;
  setLoadingTrades: (loading: boolean) => void;
  setLoadingFunds: (loading: boolean) => void;
  getPositionBySymbol: (symbol: string) => Position | undefined;
  getPendingOrders: () => Order[];
  reset: () => void;
}

function calculateTotals(positions: Position[]) {
  let totalMtm = 0;
  let totalRealized = 0;
  let openCount = 0;

  for (const pos of positions) {
    totalMtm += pos.unrealizedPnl;
    totalRealized += pos.pnl;
    if (pos.quantity !== 0) openCount++;
  }

  return {
    totalMtm,
    totalRealized,
    netPnl: totalMtm + totalRealized,
    openPositionCount: openCount,
  };
}

export const usePositionStore = create<PositionState>((set, get) => ({
  positions: [],
  orders: [],
  trades: [],
  funds: null,
  totalMtm: 0,
  totalRealized: 0,
  netPnl: 0,
  openPositionCount: 0,
  pendingOrderCount: 0,
  loadingPositions: false,
  loadingOrders: false,
  loadingTrades: false,
  loadingFunds: false,
  lastPositionUpdate: 0,
  lastOrderUpdate: 0,
  lastTradeUpdate: 0,
  lastFundUpdate: 0,

  setPositions: (positions) => {
    const totals = calculateTotals(positions);
    set({
      positions,
      ...totals,
      lastPositionUpdate: Date.now(),
      loadingPositions: false,
    });
  },

  setOrders: (orders) => {
    const pendingOrderCount = orders.filter(
      (o) => o.status === "PENDING" || o.status === "OPEN" || o.status === "TRIGGER_PENDING",
    ).length;
    set({
      orders,
      pendingOrderCount,
      lastOrderUpdate: Date.now(),
      loadingOrders: false,
    });
  },

  setTrades: (trades) => {
    set({ trades, lastTradeUpdate: Date.now(), loadingTrades: false });
  },

  setFunds: (funds) => {
    set({ funds, lastFundUpdate: Date.now(), loadingFunds: false });
  },

  updatePositionLtp: (symbol, ltp) => {
    set((state) => {
      const updated = state.positions.map((pos) => {
        if (pos.symbol !== symbol) return pos;
        const unrealizedPnl =
          pos.quantity > 0
            ? (ltp - pos.averagePrice) * pos.quantity
            : (pos.averagePrice - ltp) * Math.abs(pos.quantity);
        return { ...pos, ltp, unrealizedPnl };
      });
      const totals = calculateTotals(updated);
      return { positions: updated, ...totals };
    });
  },

  setLoadingPositions: (loading) => set({ loadingPositions: loading }),
  setLoadingOrders: (loading) => set({ loadingOrders: loading }),
  setLoadingTrades: (loading) => set({ loadingTrades: loading }),
  setLoadingFunds: (loading) => set({ loadingFunds: loading }),

  getPositionBySymbol: (symbol) => {
    return get().positions.find((p) => p.symbol === symbol && p.quantity !== 0);
  },

  getPendingOrders: () => {
    return get().orders.filter(
      (o) => o.status === "PENDING" || o.status === "OPEN" || o.status === "TRIGGER_PENDING",
    );
  },

  reset: () => {
    set({
      positions: [],
      orders: [],
      trades: [],
      funds: null,
      totalMtm: 0,
      totalRealized: 0,
      netPnl: 0,
      openPositionCount: 0,
      pendingOrderCount: 0,
    });
  },
}));
