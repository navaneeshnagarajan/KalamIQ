import { create } from "zustand";
import { persist } from "zustand/middleware";
import type {
  PayoffLeg,
  ScreenerSnapshotResponse,
  IVSurfaceResponse,
  IVSmileResponse,
  PayoffResponse,
  RiskSummaryResponse,
} from "@/lib/types";

export type AnalyticsTab =
  | "screener"
  | "iv-surface"
  | "payoff"
  | "greeks"
  | "regime";

interface AnalyticsState {
  // Tab and symbol
  activeTab: AnalyticsTab;
  underlying: string;
  setTab: (tab: AnalyticsTab) => void;
  setUnderlying: (symbol: string) => void;

  // Cached data (TanStack Query owns fetching — store is for cross-component state)
  screenerData: ScreenerSnapshotResponse | null;
  screenerLoading: boolean;
  setScreenerData: (data: ScreenerSnapshotResponse | null) => void;
  setScreenerLoading: (loading: boolean) => void;

  ivSurfaceData: IVSurfaceResponse | null;
  ivSmileData: IVSmileResponse | null;
  setIVSurfaceData: (data: IVSurfaceResponse | null) => void;
  setIVSmileData: (data: IVSmileResponse | null) => void;

  // Payoff builder legs
  payoffLegs: PayoffLeg[];
  payoffResult: PayoffResponse | null;
  addPayoffLeg: (leg: PayoffLeg) => void;
  removePayoffLeg: (index: number) => void;
  updatePayoffLeg: (index: number, leg: Partial<PayoffLeg>) => void;
  clearPayoffLegs: () => void;
  setPayoffResult: (result: PayoffResponse | null) => void;

  // Portfolio Greeks
  portfolioGreeks: RiskSummaryResponse | null;
  setPortfolioGreeks: (data: RiskSummaryResponse | null) => void;
}

export const useAnalyticsStore = create<AnalyticsState>()(
  persist(
    (set) => ({
      // Tab and symbol — persisted as user preference
      activeTab: "screener",
      underlying: "NIFTY",
      setTab: (tab) => set({ activeTab: tab }),
      setUnderlying: (symbol) =>
        set({
          underlying: symbol,
          // Clear stale data when symbol changes
          screenerData: null,
          ivSurfaceData: null,
          ivSmileData: null,
        }),

      // Screener
      screenerData: null,
      screenerLoading: false,
      setScreenerData: (data) => set({ screenerData: data }),
      setScreenerLoading: (loading) => set({ screenerLoading: loading }),

      // IV Surface
      ivSurfaceData: null,
      ivSmileData: null,
      setIVSurfaceData: (data) => set({ ivSurfaceData: data }),
      setIVSmileData: (data) => set({ ivSmileData: data }),

      // Payoff builder
      payoffLegs: [],
      payoffResult: null,
      addPayoffLeg: (leg) =>
        set((s) => ({ payoffLegs: [...s.payoffLegs, leg] })),
      removePayoffLeg: (index) =>
        set((s) => ({
          payoffLegs: s.payoffLegs.filter((_, i) => i !== index),
        })),
      updatePayoffLeg: (index, leg) =>
        set((s) => ({
          payoffLegs: s.payoffLegs.map((l, i) =>
            i === index ? { ...l, ...leg } : l,
          ),
        })),
      clearPayoffLegs: () => set({ payoffLegs: [] }),
      setPayoffResult: (result) => set({ payoffResult: result }),

      // Portfolio Greeks
      portfolioGreeks: null,
      setPortfolioGreeks: (data) => set({ portfolioGreeks: data }),
    }),
    {
      name: "kalamiq-analytics",
      // Only persist user preference state, not cached data
      partialize: (s) => ({
        activeTab: s.activeTab,
        underlying: s.underlying,
      }),
    },
  ),
);
