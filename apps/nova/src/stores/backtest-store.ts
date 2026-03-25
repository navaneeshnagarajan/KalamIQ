import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { BacktestStatus } from "@/lib/types";

interface ActiveJob {
  id: string;
  status: BacktestStatus;
  progress: number;
}

interface BacktestFormDefaults {
  strategyId: string;
  symbol: string;
  fromDate: string;
  toDate: string;
}

interface BacktestState {
  // Active jobs being polled
  activeJobs: Record<string, ActiveJob>;
  addJob: (id: string) => void;
  removeJob: (id: string) => void;
  updateJobProgress: (
    id: string,
    progress: number,
    status: BacktestStatus,
  ) => void;

  // Comparison selections (max 4 runs)
  selectedRunIds: string[];
  toggleRunSelection: (id: string) => void;
  clearSelection: () => void;

  // Currently viewed run ID
  viewedRunId: string | null;
  setViewedRunId: (id: string | null) => void;

  // Last used form values — persisted
  formDefaults: BacktestFormDefaults;
  setFormDefaults: (defaults: Partial<BacktestFormDefaults>) => void;
}

const getDefaultDates = () => {
  const to = new Date();
  const from = new Date();
  from.setMonth(from.getMonth() - 3);
  return {
    fromDate: from.toISOString().split("T")[0],
    toDate: to.toISOString().split("T")[0],
  };
};

export const useBacktestStore = create<BacktestState>()(
  persist(
    (set) => ({
      // Active jobs
      activeJobs: {},
      addJob: (id) =>
        set((s) => ({
          activeJobs: {
            ...s.activeJobs,
            [id]: { id, status: "queued", progress: 0 },
          },
        })),
      removeJob: (id) =>
        set((s) => {
          const next = { ...s.activeJobs };
          delete next[id];
          return { activeJobs: next };
        }),
      updateJobProgress: (id, progress, status) =>
        set((s) => ({
          activeJobs: {
            ...s.activeJobs,
            [id]: { ...s.activeJobs[id], progress, status },
          },
        })),

      // Comparison selections
      selectedRunIds: [],
      toggleRunSelection: (id) =>
        set((s) => {
          if (s.selectedRunIds.includes(id)) {
            return { selectedRunIds: s.selectedRunIds.filter((r) => r !== id) };
          }
          if (s.selectedRunIds.length >= 4) {
            // Drop oldest selection to keep max 4
            return {
              selectedRunIds: [...s.selectedRunIds.slice(1), id],
            };
          }
          return { selectedRunIds: [...s.selectedRunIds, id] };
        }),
      clearSelection: () => set({ selectedRunIds: [] }),

      // Viewed run
      viewedRunId: null,
      setViewedRunId: (id) => set({ viewedRunId: id }),

      // Form defaults — persisted
      formDefaults: {
        strategyId: "",
        symbol: "NIFTY",
        ...getDefaultDates(),
      },
      setFormDefaults: (defaults) =>
        set((s) => ({ formDefaults: { ...s.formDefaults, ...defaults } })),
    }),
    {
      name: "kalamiq-backtest",
      partialize: (s) => ({
        formDefaults: s.formDefaults,
        selectedRunIds: s.selectedRunIds,
      }),
    },
  ),
);
