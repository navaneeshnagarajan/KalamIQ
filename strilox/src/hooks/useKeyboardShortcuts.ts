/**
 * Global keyboard binding registry.
 * Handles all Strilox keyboard shortcuts as defined in the spec.
 * Prevents shortcuts when typing in input fields.
 */

import { useEffect, useCallback, useRef } from "react";
import { useTradingStore } from "../store/tradingStore";
import { useSettingsStore } from "../store/settingsStore";
import { usePositionStore } from "../store/positionStore";
import { playToggle } from "../utils/sound";

type ShortcutAction =
  | "buyCE"
  | "sellCE"
  | "buyPE"
  | "sellPE"
  | "closeAll"
  | "cancelAll"
  | "qty1"
  | "qty2"
  | "qty3"
  | "exit25"
  | "exit50"
  | "exit75"
  | "exit100"
  | "cycleFocus"
  | "escape"
  | "toggleOptionChain"
  | "togglePositions"
  | "toggleTrading";

interface ShortcutCallbacks {
  onBuyCE?: () => void;
  onSellCE?: () => void;
  onBuyPE?: () => void;
  onSellPE?: () => void;
  onCloseAll?: () => void;
  onCancelAll?: () => void;
  onPartialExit?: (percent: number) => void;
  onEscape?: () => void;
}

/** Convert a KeyboardEvent to a shortcut string like "Shift+ArrowUp" */
function eventToKey(e: KeyboardEvent): string {
  const parts: string[] = [];
  if (e.ctrlKey) parts.push("Ctrl");
  if (e.shiftKey) parts.push("Shift");
  if (e.altKey) parts.push("Alt");
  if (e.metaKey) parts.push("Meta");

  // Don't include modifier keys themselves
  if (!["Control", "Shift", "Alt", "Meta"].includes(e.key)) {
    parts.push(e.key);
  }

  return parts.join("+");
}

/** Check if the event target is an input element */
function isInputFocused(e: KeyboardEvent): boolean {
  const target = e.target as HTMLElement;
  const tag = target.tagName.toLowerCase();
  return (
    tag === "input" ||
    tag === "textarea" ||
    tag === "select" ||
    target.isContentEditable
  );
}

export function useKeyboardShortcuts(callbacks: ShortcutCallbacks = {}) {
  const callbacksRef = useRef(callbacks);
  callbacksRef.current = callbacks;

  const handleKeyDown = useCallback((e: KeyboardEvent) => {
    // Skip shortcuts when typing in inputs (except Escape and F-keys)
    if (isInputFocused(e) && !e.key.startsWith("F") && e.key !== "Escape") {
      return;
    }

    const key = eventToKey(e);
    const keybinds = useSettingsStore.getState().keybinds;
    const tradingStore = useTradingStore.getState();
    const soundEnabled = useSettingsStore.getState().soundEnabled;
    const cb = callbacksRef.current;

    // Match the key against registered shortcuts
    let matched = true;

    if (key === keybinds.toggleTrading) {
      e.preventDefault();
      tradingStore.toggleTrading();
      if (soundEnabled) playToggle(!tradingStore.tradingEnabled);
    } else if (key === keybinds.buyCE) {
      e.preventDefault();
      cb.onBuyCE?.();
    } else if (key === keybinds.sellCE) {
      e.preventDefault();
      cb.onSellCE?.();
    } else if (key === keybinds.buyPE) {
      e.preventDefault();
      cb.onBuyPE?.();
    } else if (key === keybinds.sellPE) {
      e.preventDefault();
      cb.onSellPE?.();
    } else if (key === keybinds.closeAll) {
      e.preventDefault();
      cb.onCloseAll?.();
    } else if (key === keybinds.cancelAll) {
      e.preventDefault();
      cb.onCancelAll?.();
    } else if (key === keybinds.qty1) {
      e.preventDefault();
      tradingStore.setLots(1);
    } else if (key === keybinds.qty2) {
      e.preventDefault();
      tradingStore.setLots(2);
    } else if (key === keybinds.qty3) {
      e.preventDefault();
      tradingStore.setLots(3);
    } else if (key === keybinds.exit25) {
      e.preventDefault();
      cb.onPartialExit?.(25);
    } else if (key === keybinds.exit50) {
      e.preventDefault();
      cb.onPartialExit?.(50);
    } else if (key === keybinds.exit75) {
      e.preventDefault();
      cb.onPartialExit?.(75);
    } else if (key === keybinds.exit100) {
      e.preventDefault();
      cb.onPartialExit?.(100);
    } else if (key === keybinds.cycleFocus) {
      e.preventDefault();
      tradingStore.cycleFocusedPanel();
    } else if (key === keybinds.escape) {
      e.preventDefault();
      cb.onEscape?.();
    } else if (key === keybinds.toggleOptionChain) {
      e.preventDefault();
      useSettingsStore.getState().toggleOptionChain();
    } else if (key === keybinds.togglePositions) {
      e.preventDefault();
      useSettingsStore.getState().togglePositions();
    } else {
      matched = false;
    }

    // Prevent default only if we matched a shortcut
    if (matched) {
      e.stopPropagation();
    }
  }, []);

  useEffect(() => {
    window.addEventListener("keydown", handleKeyDown, { capture: true });
    return () => {
      window.removeEventListener("keydown", handleKeyDown, { capture: true });
    };
  }, [handleKeyDown]);
}
