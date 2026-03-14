/**
 * User preferences — theme, keybinds, confirmations, sound, etc.
 * Persisted to localStorage.
 */

import { create } from "zustand";

type Theme = "dark" | "light";

interface KeyBindings {
  buyCE: string;
  sellCE: string;
  buyPE: string;
  sellPE: string;
  closeAll: string;
  cancelAll: string;
  qty1: string;
  qty2: string;
  qty3: string;
  exit25: string;
  exit50: string;
  exit75: string;
  exit100: string;
  cycleFocus: string;
  escape: string;
  toggleOptionChain: string;
  togglePositions: string;
  toggleTrading: string;
}

interface SettingsState {
  /** UI theme */
  theme: Theme;

  /** Keyboard shortcut bindings */
  keybinds: KeyBindings;

  /** Whether to show confirmation dialogs for dangerous actions */
  confirmCloseAll: boolean;
  confirmCancelAll: boolean;
  confirmLargeOrders: boolean;

  /** Large order threshold (in lots) */
  largeOrderThreshold: number;

  /** Sound settings */
  soundEnabled: boolean;
  soundVolume: number; // 0-1

  /** Show option chain panel */
  showOptionChain: boolean;

  /** Show positions panel */
  showPositions: boolean;

  /** Active bottom tab */
  activeBottomTab: "positions" | "orders" | "trades" | "optionchain";

  /** Auto-adjust strike to ATM on spot price change */
  autoAdjustStrike: boolean;

  /** Default product type */
  defaultProduct: "MIS" | "NRML";

  // ─── Actions ─────────────────────────────────────────────────────────

  setTheme: (theme: Theme) => void;
  setKeybind: (action: keyof KeyBindings, key: string) => void;
  resetKeybinds: () => void;
  setConfirmCloseAll: (v: boolean) => void;
  setConfirmCancelAll: (v: boolean) => void;
  setConfirmLargeOrders: (v: boolean) => void;
  setLargeOrderThreshold: (lots: number) => void;
  setSoundEnabled: (v: boolean) => void;
  setSoundVolume: (v: number) => void;
  toggleOptionChain: () => void;
  togglePositions: () => void;
  setActiveBottomTab: (tab: "positions" | "orders" | "trades" | "optionchain") => void;
  setAutoAdjustStrike: (v: boolean) => void;
  setDefaultProduct: (product: "MIS" | "NRML") => void;
}

const DEFAULT_KEYBINDS: KeyBindings = {
  buyCE: "Shift+ArrowUp",
  sellCE: "Shift+ArrowDown",
  buyPE: "Ctrl+Shift+ArrowUp",
  sellPE: "Ctrl+Shift+ArrowDown",
  closeAll: "F6",
  cancelAll: "F7",
  qty1: "1",
  qty2: "2",
  qty3: "3",
  exit25: "q",
  exit50: "h",
  exit75: "t",
  exit100: "a",
  cycleFocus: "Tab",
  escape: "Escape",
  toggleOptionChain: "o",
  togglePositions: "p",
  toggleTrading: " ", // Space
};

/** Load settings from localStorage */
function loadPersistedSettings(): Partial<SettingsState> {
  try {
    const stored = localStorage.getItem("strilox-settings");
    if (stored) {
      return JSON.parse(stored);
    }
  } catch {
    // Ignore parse errors
  }
  return {};
}

/** Persist settings to localStorage */
function persistSettings(state: SettingsState): void {
  try {
    const toStore = {
      theme: state.theme,
      keybinds: state.keybinds,
      confirmCloseAll: state.confirmCloseAll,
      confirmCancelAll: state.confirmCancelAll,
      confirmLargeOrders: state.confirmLargeOrders,
      largeOrderThreshold: state.largeOrderThreshold,
      soundEnabled: state.soundEnabled,
      soundVolume: state.soundVolume,
      autoAdjustStrike: state.autoAdjustStrike,
      defaultProduct: state.defaultProduct,
    };
    localStorage.setItem("strilox-settings", JSON.stringify(toStore));
  } catch {
    // Ignore storage errors
  }
}

export const useSettingsStore = create<SettingsState>((set, get) => {
  const persisted = loadPersistedSettings();

  return {
    theme: "dark",
    keybinds: { ...DEFAULT_KEYBINDS },
    confirmCloseAll: true,
    confirmCancelAll: true,
    confirmLargeOrders: true,
    largeOrderThreshold: 5,
    soundEnabled: true,
    soundVolume: 0.5,
    showOptionChain: false,
    showPositions: true,
    activeBottomTab: "positions",
    autoAdjustStrike: false,
    defaultProduct: "MIS",
    // Override with persisted values
    ...persisted,

    setTheme: (theme) => {
      set({ theme });
      persistSettings({ ...get(), theme });
    },

    setKeybind: (action, key) => {
      const keybinds = { ...get().keybinds, [action]: key };
      set({ keybinds });
      persistSettings({ ...get(), keybinds });
    },

    resetKeybinds: () => {
      set({ keybinds: { ...DEFAULT_KEYBINDS } });
      persistSettings({ ...get(), keybinds: { ...DEFAULT_KEYBINDS } });
    },

    setConfirmCloseAll: (v) => {
      set({ confirmCloseAll: v });
      persistSettings({ ...get(), confirmCloseAll: v });
    },

    setConfirmCancelAll: (v) => {
      set({ confirmCancelAll: v });
      persistSettings({ ...get(), confirmCancelAll: v });
    },

    setConfirmLargeOrders: (v) => {
      set({ confirmLargeOrders: v });
      persistSettings({ ...get(), confirmLargeOrders: v });
    },

    setLargeOrderThreshold: (lots) => {
      set({ largeOrderThreshold: lots });
      persistSettings({ ...get(), largeOrderThreshold: lots });
    },

    setSoundEnabled: (v) => {
      set({ soundEnabled: v });
      persistSettings({ ...get(), soundEnabled: v });
    },

    setSoundVolume: (v) => {
      set({ soundVolume: v });
      persistSettings({ ...get(), soundVolume: v });
    },

    toggleOptionChain: () => {
      set((s) => ({
        showOptionChain: !s.showOptionChain,
        activeBottomTab: !s.showOptionChain ? "optionchain" : s.activeBottomTab,
      }));
    },

    togglePositions: () => {
      set((s) => ({
        showPositions: !s.showPositions,
        activeBottomTab: !s.showPositions ? "positions" : s.activeBottomTab,
      }));
    },

    setActiveBottomTab: (tab) => set({ activeBottomTab: tab }),

    setAutoAdjustStrike: (v) => {
      set({ autoAdjustStrike: v });
      persistSettings({ ...get(), autoAdjustStrike: v });
    },

    setDefaultProduct: (product) => {
      set({ defaultProduct: product });
      persistSettings({ ...get(), defaultProduct: product });
    },
  };
});
