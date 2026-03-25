import { create } from "zustand";
import { api } from "@/lib/api-client";
import type { Strategy, TradingMode, MarketRegime } from "@/lib/types";

interface StrategyState {
  // Data
  strategies: Strategy[];
  regime: MarketRegime | null;
  loading: boolean;
  error: string | null;

  // UI state
  activeConfigId: string | null;
  setActiveConfigId: (id: string | null) => void;

  // Actions
  fetchStrategies: () => Promise<void>;
  fetchRegime: () => Promise<void>;
  startStrategy: (
    id: string,
    mode: TradingMode,
    config?: Record<string, unknown>,
  ) => Promise<void>;
  stopStrategy: (id: string) => Promise<void>;
  updateConfig: (id: string, config: Record<string, unknown>) => Promise<void>;
}

interface StrategyListResponse {
  strategies: Strategy[];
  regime: MarketRegime | null;
}

export const useStrategyStore = create<StrategyState>()((set, get) => ({
  strategies: [],
  regime: null,
  loading: false,
  error: null,
  activeConfigId: null,

  setActiveConfigId: (id) => set({ activeConfigId: id }),

  fetchStrategies: async () => {
    set({ loading: true, error: null });
    try {
      const data = await api.get<StrategyListResponse>("/strategies");
      set({
        strategies: data.strategies,
        regime: data.regime,
        loading: false,
      });
    } catch (err) {
      set({
        error:
          err instanceof Error ? err.message : "Failed to fetch strategies",
        loading: false,
      });
    }
  },

  fetchRegime: async () => {
    try {
      const regime = await api.get<MarketRegime>("/strategies/regime");
      set({ regime });
    } catch {
      // Non-critical, ignore
    }
  },

  startStrategy: async (id, mode, config) => {
    set({ error: null });
    try {
      const updated = await api.post<Strategy>(`/strategies/${id}/start`, {
        mode,
        config,
      });
      set((s) => ({
        strategies: s.strategies.map((st) => (st.id === id ? updated : st)),
      }));
    } catch (err) {
      set({
        error: err instanceof Error ? err.message : "Failed to start strategy",
      });
      throw err;
    }
  },

  stopStrategy: async (id) => {
    set({ error: null });
    try {
      const updated = await api.post<Strategy>(`/strategies/${id}/stop`);
      set((s) => ({
        strategies: s.strategies.map((st) => (st.id === id ? updated : st)),
      }));
    } catch (err) {
      set({
        error: err instanceof Error ? err.message : "Failed to stop strategy",
      });
      throw err;
    }
  },

  updateConfig: async (id, config) => {
    set({ error: null });
    try {
      await api.put(`/strategies/${id}/config`, { config });
      // Refetch to get updated state
      await get().fetchStrategies();
    } catch (err) {
      set({
        error: err instanceof Error ? err.message : "Failed to update config",
      });
      throw err;
    }
  },
}));
