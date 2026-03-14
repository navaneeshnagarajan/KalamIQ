/**
 * Confirmation modal for dangerous actions (close all, cancel all, large orders).
 * Renders as a centered overlay with backdrop blur.
 */

import { useCallback, useEffect, useRef } from "react";

interface OrderConfirmDialogProps {
  title: string;
  message: string;
  onConfirm: () => void;
  onCancel: () => void;
  confirmLabel?: string;
  cancelLabel?: string;
  variant?: "danger" | "warning";
}

export function OrderConfirmDialog({
  title,
  message,
  onConfirm,
  onCancel,
  confirmLabel = "Confirm",
  cancelLabel = "Cancel",
  variant = "danger",
}: OrderConfirmDialogProps) {
  const confirmRef = useRef<HTMLButtonElement>(null);

  // Focus confirm button on mount
  useEffect(() => {
    confirmRef.current?.focus();
  }, []);

  // Handle Escape key
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        e.stopPropagation();
        onCancel();
      } else if (e.key === "Enter") {
        e.preventDefault();
        e.stopPropagation();
        onConfirm();
      }
    };

    window.addEventListener("keydown", handleKeyDown, { capture: true });
    return () => window.removeEventListener("keydown", handleKeyDown, { capture: true });
  }, [onConfirm, onCancel]);

  const confirmColor =
    variant === "danger"
      ? "bg-accent-red hover:bg-accent-red/80"
      : "bg-accent-orange hover:bg-accent-orange/80";

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      {/* Backdrop */}
      <div
        className="absolute inset-0 bg-black/60 backdrop-blur-sm"
        onClick={onCancel}
      />

      {/* Dialog */}
      <div className="relative bg-surface-2 border border-surface-3 rounded-lg shadow-2xl p-5 max-w-sm w-full mx-4 animate-in fade-in zoom-in-95 duration-150">
        {/* Title */}
        <h3 className="text-sm font-semibold text-text-primary mb-2">{title}</h3>

        {/* Message */}
        <p className="text-xs text-text-secondary mb-5 leading-relaxed">{message}</p>

        {/* Actions */}
        <div className="flex items-center justify-end gap-2">
          <button
            onClick={onCancel}
            className="px-4 py-1.5 text-xs font-medium bg-surface-3 text-text-secondary rounded hover:bg-surface-3/80 hover:text-text-primary transition-colors"
          >
            {cancelLabel}
          </button>
          <button
            ref={confirmRef}
            onClick={onConfirm}
            className={`px-4 py-1.5 text-xs font-semibold text-white rounded transition-colors ${confirmColor}`}
          >
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
