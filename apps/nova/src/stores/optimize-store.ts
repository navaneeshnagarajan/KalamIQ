import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { OptimizeStatus, MutationMode } from "@/lib/types";

interface ActiveRun {
  id: string;
  status: OptimizeStatus;
}

interface OptimizeFormDefaults {
  strategyId: string;
  symbol: string;
  fromDate: string;
  toDate: string;
  mutationMode: MutationMode;
  maxIterations: number;
  concurrency: number;
}

interface OptimizeState {
  activeRun: ActiveRun | null;
  setActiveRun: (run: ActiveRun | null) => void;
  updateActiveStatus: (status: OptimizeStatus) => void;

  viewedRunId: string | null;
  setViewedRunId: (id: string | null) => void;

  formDefaults: OptimizeFormDefaults;
  setFormDefaults: (defaults: Partial<OptimizeFormDefaults>) => void;
}

const getDefaultDates = () => {
  const to = new Date();
  const from = new Date();
  from.setMonth(from.getMonth() - 6);
  return {
    fromDate: from.toISOString().split("T")[0],
    toDate: to.toISOString().split("T")[0],
  };
};

export const useOptimizeStore = create<OptimizeState>()(
  persist(
    (set) => ({
      activeRun: null,
      setActiveRun: (run) => set({ activeRun: run }),
      updateActiveStatus: (status) =>
        set((s) => ({
          activeRun: s.activeRun ? { ...s.activeRun, status } : null,
        })),

      viewedRunId: null,
      setViewedRunId: (id) => set({ viewedRunId: id }),

      formDefaults: {
        strategyId: "straddle",
        symbol: "NIFTY",
        ...getDefaultDates(),
        mutationMode: "llm",
        maxIterations: 50,
        concurrency: 4,
      },
      setFormDefaults: (defaults) =>
        set((s) => ({ formDefaults: { ...s.formDefaults, ...defaults } })),
    }),
    {
      name: "kalamiq-optimize",
      partialize: (s) => ({ formDefaults: s.formDefaults }),
    },
  ),
);
