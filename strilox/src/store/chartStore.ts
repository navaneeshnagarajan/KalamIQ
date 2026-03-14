/**
 * Chart settings and indicator toggle state.
 */

import { create } from "zustand";
import type { ChartRole, IndicatorType, TimeInterval } from "../types/chart";

interface IndicatorState {
  enabled: boolean;
  params: Record<string, number>;
  color: string;
  lineWidth: number;
}

interface ChartPanelState {
  interval: TimeInterval;
  showVolume: boolean;
  indicators: Record<IndicatorType, IndicatorState>;
}

interface ChartStoreState {
  /** Per-chart-role settings */
  panels: Record<ChartRole, ChartPanelState>;

  /** Whether crosshair sync is enabled across charts */
  crosshairSyncEnabled: boolean;

  /** Whether time scale sync is enabled across charts */
  timeScaleSyncEnabled: boolean;

  /** Global chart interval (applied to all panels) */
  globalInterval: TimeInterval;

  // ─── Actions ─────────────────────────────────────────────────────────

  setInterval: (role: ChartRole, interval: TimeInterval) => void;
  setGlobalInterval: (interval: TimeInterval) => void;
  toggleVolume: (role: ChartRole) => void;
  toggleIndicator: (role: ChartRole, indicator: IndicatorType) => void;
  setIndicatorParams: (role: ChartRole, indicator: IndicatorType, params: Record<string, number>) => void;
  setIndicatorColor: (role: ChartRole, indicator: IndicatorType, color: string) => void;
  toggleCrosshairSync: () => void;
  toggleTimeScaleSync: () => void;
}

const defaultIndicators: Record<IndicatorType, IndicatorState> = {
  vwap: {
    enabled: true,
    params: {},
    color: "#ffd600",
    lineWidth: 1,
  },
  ema: {
    enabled: false,
    params: { period: 20 },
    color: "#2979ff",
    lineWidth: 1,
  },
  supertrend: {
    enabled: false,
    params: { period: 10, multiplier: 3 },
    color: "#00c853",
    lineWidth: 2,
  },
  bollingerBands: {
    enabled: false,
    params: { period: 20, stdDev: 2 },
    color: "#9e9ea8",
    lineWidth: 1,
  },
};

function createDefaultPanel(): ChartPanelState {
  return {
    interval: "5m",
    showVolume: true,
    indicators: JSON.parse(JSON.stringify(defaultIndicators)),
  };
}

export const useChartStore = create<ChartStoreState>((set) => ({
  panels: {
    ce: createDefaultPanel(),
    spot: createDefaultPanel(),
    pe: createDefaultPanel(),
  },
  crosshairSyncEnabled: true,
  timeScaleSyncEnabled: true,
  globalInterval: "5m",

  setInterval: (role, interval) => {
    set((state) => ({
      panels: {
        ...state.panels,
        [role]: { ...state.panels[role], interval },
      },
    }));
  },

  setGlobalInterval: (interval) => {
    set((state) => ({
      globalInterval: interval,
      panels: {
        ce: { ...state.panels.ce, interval },
        spot: { ...state.panels.spot, interval },
        pe: { ...state.panels.pe, interval },
      },
    }));
  },

  toggleVolume: (role) => {
    set((state) => ({
      panels: {
        ...state.panels,
        [role]: { ...state.panels[role], showVolume: !state.panels[role].showVolume },
      },
    }));
  },

  toggleIndicator: (role, indicator) => {
    set((state) => {
      const panel = state.panels[role];
      const ind = panel.indicators[indicator];
      return {
        panels: {
          ...state.panels,
          [role]: {
            ...panel,
            indicators: {
              ...panel.indicators,
              [indicator]: { ...ind, enabled: !ind.enabled },
            },
          },
        },
      };
    });
  },

  setIndicatorParams: (role, indicator, params) => {
    set((state) => {
      const panel = state.panels[role];
      const ind = panel.indicators[indicator];
      return {
        panels: {
          ...state.panels,
          [role]: {
            ...panel,
            indicators: {
              ...panel.indicators,
              [indicator]: { ...ind, params: { ...ind.params, ...params } },
            },
          },
        },
      };
    });
  },

  setIndicatorColor: (role, indicator, color) => {
    set((state) => {
      const panel = state.panels[role];
      const ind = panel.indicators[indicator];
      return {
        panels: {
          ...state.panels,
          [role]: {
            ...panel,
            indicators: {
              ...panel.indicators,
              [indicator]: { ...ind, color },
            },
          },
        },
      };
    });
  },

  toggleCrosshairSync: () => set((s) => ({ crosshairSyncEnabled: !s.crosshairSyncEnabled })),
  toggleTimeScaleSync: () => set((s) => ({ timeScaleSyncEnabled: !s.timeScaleSyncEnabled })),
}));
