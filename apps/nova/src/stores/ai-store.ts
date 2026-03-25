import { create } from "zustand";
import { api } from "@/lib/api-client";
import type {
  ForecastResponse,
  RLActionResponse,
  SignalResponse,
} from "@/lib/types";

interface AIState {
  // Signal state
  signal: SignalResponse | null;
  signalLoading: boolean;
  signalError: string | null;

  // Forecast state
  forecast: ForecastResponse | null;
  forecastLoading: boolean;
  forecastError: string | null;

  // RL action state
  rlAction: RLActionResponse | null;
  rlActionLoading: boolean;
  rlActionError: string | null;

  // Overlay visibility toggles
  showSignalOverlay: boolean;
  showForecastOverlay: boolean;
  showPredictedLevels: boolean;

  // Actions
  fetchSignal: (symbol: string, timeframe?: string) => Promise<void>;
  fetchForecast: (
    symbol: string,
    horizon?: number,
    timeframe?: string,
  ) => Promise<void>;
  fetchRLAction: (symbol: string) => Promise<void>;
  toggleSignalOverlay: () => void;
  toggleForecastOverlay: () => void;
  togglePredictedLevels: () => void;
  clearAI: () => void;
}

export const useAIStore = create<AIState>()((set) => ({
  // Signal
  signal: null,
  signalLoading: false,
  signalError: null,

  // Forecast
  forecast: null,
  forecastLoading: false,
  forecastError: null,

  // RL action
  rlAction: null,
  rlActionLoading: false,
  rlActionError: null,

  // Overlays (default all hidden)
  showSignalOverlay: false,
  showForecastOverlay: false,
  showPredictedLevels: false,

  fetchSignal: async (symbol, timeframe = "5m") => {
    set({ signalLoading: true, signalError: null });
    try {
      const result = await api.post<SignalResponse>("/ai/signal", {
        symbol,
        timeframe,
      });
      set({ signal: result, signalLoading: false });
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "Signal fetch failed";
      set({ signalError: message, signalLoading: false });
    }
  },

  fetchForecast: async (symbol, horizon = 12, timeframe = "5m") => {
    set({ forecastLoading: true, forecastError: null });
    try {
      const result = await api.post<ForecastResponse>("/ai/forecast", {
        symbol,
        timeframe,
        horizon,
      });
      set({ forecast: result, forecastLoading: false });
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "Forecast fetch failed";
      set({ forecastError: message, forecastLoading: false });
    }
  },

  fetchRLAction: async (symbol) => {
    set({ rlActionLoading: true, rlActionError: null });
    try {
      const result = await api.post<RLActionResponse>("/ai/rl-action", {
        symbol,
      });
      set({ rlAction: result, rlActionLoading: false });
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "RL action fetch failed";
      set({ rlActionError: message, rlActionLoading: false });
    }
  },

  toggleSignalOverlay: () =>
    set((s) => ({ showSignalOverlay: !s.showSignalOverlay })),

  toggleForecastOverlay: () =>
    set((s) => ({ showForecastOverlay: !s.showForecastOverlay })),

  togglePredictedLevels: () =>
    set((s) => ({ showPredictedLevels: !s.showPredictedLevels })),

  clearAI: () =>
    set({
      signal: null,
      signalError: null,
      forecast: null,
      forecastError: null,
      rlAction: null,
      rlActionError: null,
    }),
}));
