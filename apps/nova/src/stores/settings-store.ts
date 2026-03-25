import { create } from "zustand";
import { persist } from "zustand/middleware";
import type {
  RiskParams,
  LLMConfig,
  NotificationConfig,
  SettingsResponse,
} from "@/lib/types";

interface SettingsState {
  // Local-only UI preferences (persisted to localStorage)
  animationIntensity: "full" | "reduced" | "none";
  performanceMode: boolean;
  layoutPreset: "default" | "compact" | "wide";

  // Server-synced settings (loaded from API)
  risk: RiskParams | null;
  llm: LLMConfig | null;
  notifications: NotificationConfig | null;
  apiKeysConfigured: Record<string, boolean>;

  // Actions
  setAnimationIntensity: (v: "full" | "reduced" | "none") => void;
  setPerformanceMode: (v: boolean) => void;
  setLayoutPreset: (v: "default" | "compact" | "wide") => void;
  setServerSettings: (settings: SettingsResponse) => void;
}

export const useSettingsStore = create<SettingsState>()(
  persist(
    (set) => ({
      // Local defaults
      animationIntensity: "full",
      performanceMode: false,
      layoutPreset: "default",

      // Server settings (null until loaded)
      risk: null,
      llm: null,
      notifications: null,
      apiKeysConfigured: {},

      // Actions
      setAnimationIntensity: (v) => set({ animationIntensity: v }),
      setPerformanceMode: (v) => set({ performanceMode: v }),
      setLayoutPreset: (v) => set({ layoutPreset: v }),
      setServerSettings: (settings) =>
        set({
          risk: settings.risk,
          llm: settings.llm,
          notifications: settings.notifications,
          apiKeysConfigured: settings.api_keys_configured,
        }),
    }),
    {
      name: "kalamiq-settings",
      // Only persist local UI preferences to localStorage
      partialize: (state) => ({
        animationIntensity: state.animationIntensity,
        performanceMode: state.performanceMode,
        layoutPreset: state.layoutPreset,
      }),
    },
  ),
);
