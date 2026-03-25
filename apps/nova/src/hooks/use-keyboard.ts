import { useEffect, useCallback } from "react";
import { useRouter } from "@tanstack/react-router";
import { useLayoutStore } from "@/stores/layout-store";
import { useTradingStore } from "@/stores/trading-store";

/**
 * Global keyboard shortcuts for KalamIQ Nova.
 *
 * Navigation:
 *   Ctrl+K        -- Command palette
 *   Ctrl+1..8     -- Navigate to page by sidebar index
 *   Ctrl+B        -- Toggle sidebar
 *
 * Trading:
 *   B             -- Set order side to BUY (when not in input)
 *   S             -- Set order side to SELL (when not in input)
 *   Shift+Enter   -- Place order (from anywhere)
 *   Escape        -- Reset order form / close dialogs
 *   Shift+K       -- Kill switch confirmation dialog
 *
 * Mount this once in the AppShell.
 */

const NAV_ROUTES = [
  "/chat",
  "/dashboard",
  "/charts",
  "/positions",
  "/strategies",
  "/backtest",
  "/analytics",
  "/settings",
];

export function useKeyboardShortcuts() {
  const router = useRouter();
  const toggleCommandPalette = useLayoutStore((s) => s.toggleCommandPalette);
  const toggleSidebar = useLayoutStore((s) => s.toggleSidebar);
  const setOrderForm = useTradingStore((s) => s.setOrderForm);
  const resetOrderForm = useTradingStore((s) => s.resetOrderForm);

  const isInputFocused = useCallback(() => {
    const tag = document.activeElement?.tagName?.toLowerCase();
    return tag === "input" || tag === "textarea" || tag === "select";
  }, []);

  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      const ctrl = e.ctrlKey || e.metaKey;

      // Ctrl+K -- Command palette
      if (ctrl && e.key === "k") {
        e.preventDefault();
        toggleCommandPalette();
        return;
      }

      // Ctrl+B -- Toggle sidebar
      if (ctrl && e.key === "b") {
        e.preventDefault();
        toggleSidebar();
        return;
      }

      // Ctrl+1..8 -- Navigate to page
      if (ctrl && e.key >= "1" && e.key <= "8") {
        e.preventDefault();
        const idx = parseInt(e.key) - 1;
        const route = NAV_ROUTES[idx];
        if (route) {
          void router.navigate({ to: route });
        }
        return;
      }

      // Skip single-key shortcuts when typing in an input
      if (isInputFocused()) return;

      // B -- BUY
      if ((e.key === "b" || e.key === "B") && !e.shiftKey && !ctrl) {
        setOrderForm({ side: "BUY" });
        return;
      }

      // S -- SELL
      if ((e.key === "s" || e.key === "S") && !e.shiftKey && !ctrl) {
        setOrderForm({ side: "SELL" });
        return;
      }

      // Escape -- Reset / close
      if (e.key === "Escape") {
        resetOrderForm();
        return;
      }
    };

    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [
    router,
    toggleCommandPalette,
    toggleSidebar,
    setOrderForm,
    resetOrderForm,
    isInputFocused,
  ]);
}
