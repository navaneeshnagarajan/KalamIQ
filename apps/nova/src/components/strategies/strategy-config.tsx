import { useState, useEffect } from "react";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Save, X } from "lucide-react";
import { useStrategyStore } from "@/stores/strategy-store";
import type { Strategy } from "@/lib/types";

// Strategy-specific config fields
const CONFIG_FIELDS: Record<
  string,
  Array<{
    key: string;
    label: string;
    type: "text" | "number" | "time";
    description?: string;
  }>
> = {
  straddle: [
    { key: "symbol", label: "Symbol", type: "text" },
    { key: "lot_size", label: "Lot Size", type: "number" },
    { key: "max_rolls", label: "Max Rolls/Day", type: "number" },
    { key: "entry_time", label: "Entry Time", type: "time" },
    { key: "exit_time", label: "Exit Time", type: "time" },
    {
      key: "roll_threshold_pct",
      label: "Roll Threshold %",
      type: "number",
      description: "Spot move % to trigger roll (e.g. 0.004 = 0.4%)",
    },
  ],
  strangle: [
    { key: "symbol", label: "Symbol", type: "text" },
    { key: "lot_size", label: "Lot Size", type: "number" },
    { key: "max_adjustments", label: "Max Adjustments", type: "number" },
    { key: "entry_time", label: "Entry Time", type: "time" },
    { key: "exit_time", label: "Exit Time", type: "time" },
    {
      key: "premium_double_factor",
      label: "Premium Factor",
      type: "number",
      description: "Adjustment trigger (e.g. 2.0 = premium doubles)",
    },
  ],
  orb_scalp: [
    { key: "symbol", label: "Symbol", type: "text" },
    { key: "lot_size", label: "Lot Size", type: "number" },
    { key: "orb_start", label: "ORB Start", type: "time" },
    { key: "orb_end", label: "ORB End", type: "time" },
    { key: "exit_time", label: "Exit Time", type: "time" },
    {
      key: "target_pct",
      label: "Target %",
      type: "number",
      description: "Target as fraction of ORB range",
    },
    {
      key: "stoploss_pct",
      label: "Stop Loss %",
      type: "number",
      description: "SL as fraction of premium drop",
    },
  ],
};

// Risk fields shared by all strategies
const RISK_FIELDS = [
  {
    key: "risk.max_loss_per_day",
    label: "Max Loss/Day (INR)",
    type: "number" as const,
  },
  {
    key: "risk.max_loss_per_trade",
    label: "Max Loss/Trade (INR)",
    type: "number" as const,
  },
  {
    key: "risk.max_position_value",
    label: "Max Position Value (INR)",
    type: "number" as const,
  },
];

interface StrategyConfigProps {
  strategy: Strategy | null;
  open: boolean;
  onClose: () => void;
}

export function StrategyConfig({
  strategy,
  open,
  onClose,
}: StrategyConfigProps) {
  const { updateConfig } = useStrategyStore();
  const [formData, setFormData] = useState<Record<string, unknown>>({});
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (strategy?.config) {
      setFormData({ ...strategy.config });
    }
  }, [strategy]);

  if (!strategy) return null;

  const fields = CONFIG_FIELDS[strategy.id] ?? [];
  const isRunning =
    strategy.status === "running" || strategy.status === "armed";

  const getNestedValue = (key: string): unknown => {
    const parts = key.split(".");
    let val: unknown = formData;
    for (const p of parts) {
      if (val && typeof val === "object") {
        val = (val as Record<string, unknown>)[p];
      } else {
        return "";
      }
    }
    return val ?? "";
  };

  const setNestedValue = (key: string, value: unknown) => {
    const parts = key.split(".");
    setFormData((prev) => {
      const next = { ...prev };
      if (parts.length === 1) {
        next[parts[0]] = value;
      } else {
        const parent = parts[0];
        const child = parts[1];
        next[parent] = {
          ...((next[parent] as Record<string, unknown>) ?? {}),
          [child]: value,
        };
      }
      return next;
    });
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      await updateConfig(strategy.id, formData);
      onClose();
    } catch {
      // Error handled in store
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={(v) => !v && onClose()}>
      <DialogContent className="cosmic-card max-w-lg border-cosmic-border bg-nebula">
        <DialogHeader>
          <DialogTitle className="text-star-white">
            {strategy.displayName} Configuration
          </DialogTitle>
        </DialogHeader>

        {isRunning && (
          <div className="rounded-lg bg-supernova/10 p-3 text-sm text-supernova">
            Stop the strategy before editing configuration.
          </div>
        )}

        <div className="space-y-4 max-h-[60vh] overflow-y-auto pr-2">
          {/* Strategy-specific fields */}
          <div className="space-y-3">
            <h3 className="text-sm font-medium text-moonlight">Parameters</h3>
            {fields.map((field) => (
              <div key={field.key} className="space-y-1">
                <Label className="text-xs text-dim">{field.label}</Label>
                <Input
                  type={
                    field.type === "time"
                      ? "time"
                      : field.type === "number"
                        ? "number"
                        : "text"
                  }
                  step={field.type === "number" ? "any" : undefined}
                  value={String(getNestedValue(field.key) ?? "")}
                  onChange={(e) =>
                    setNestedValue(
                      field.key,
                      field.type === "number"
                        ? parseFloat(e.target.value) || 0
                        : e.target.value,
                    )
                  }
                  disabled={isRunning}
                  className="bg-stardust border-cosmic-border text-star-white"
                />
                {field.description && (
                  <p className="text-xs text-dim">{field.description}</p>
                )}
              </div>
            ))}
          </div>

          {/* Risk parameters */}
          <div className="space-y-3">
            <h3 className="text-sm font-medium text-moonlight">Risk Limits</h3>
            {RISK_FIELDS.map((field) => (
              <div key={field.key} className="space-y-1">
                <Label className="text-xs text-dim">{field.label}</Label>
                <Input
                  type="number"
                  step="any"
                  value={String(getNestedValue(field.key) ?? "")}
                  onChange={(e) =>
                    setNestedValue(field.key, parseFloat(e.target.value) || 0)
                  }
                  disabled={isRunning}
                  className="bg-stardust border-cosmic-border text-star-white"
                />
              </div>
            ))}
          </div>
        </div>

        <DialogFooter className="gap-2">
          <Button variant="ghost" onClick={onClose} className="text-moonlight">
            <X size={14} className="mr-1" />
            Cancel
          </Button>
          <Button
            onClick={handleSave}
            disabled={isRunning || saving}
            className="bg-nova-cyan/20 text-nova-cyan hover:bg-nova-cyan/30"
          >
            <Save size={14} className="mr-1" />
            {saving ? "Saving..." : "Save"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
