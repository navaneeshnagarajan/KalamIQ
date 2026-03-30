import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { SimulationStatus } from "@/lib/types";

interface ActiveSimRun {
  id: string;
  status: SimulationStatus;
}

interface SimulationFormDefaults {
  symbol: string;
  marketDate: string;
  agentCount: number;
  ticksPerRun: number;
  scenarioText: string;
}

interface SimulationState {
  activeRun: ActiveSimRun | null;
  setActiveRun: (run: ActiveSimRun | null) => void;

  viewedRunId: string | null;
  setViewedRunId: (id: string | null) => void;

  formDefaults: SimulationFormDefaults;
  setFormDefaults: (defaults: Partial<SimulationFormDefaults>) => void;
}

export const useSimulationStore = create<SimulationState>()(
  persist(
    (set) => ({
      activeRun: null,
      setActiveRun: (run) => set({ activeRun: run }),

      viewedRunId: null,
      setViewedRunId: (id) => set({ viewedRunId: id }),

      formDefaults: {
        symbol: "NIFTY",
        marketDate: new Date().toISOString().split("T")[0],
        agentCount: 50,
        ticksPerRun: 100,
        scenarioText: "",
      },
      setFormDefaults: (defaults) =>
        set((s) => ({ formDefaults: { ...s.formDefaults, ...defaults } })),
    }),
    {
      name: "kalamiq-simulation",
      partialize: (s) => ({ formDefaults: s.formDefaults }),
    },
  ),
);
