import { useState, useEffect } from "react";
import { ShieldAlert } from "lucide-react";
import type { RiskParams } from "@/lib/types";

interface RiskTabProps {
  risk: RiskParams | null;
  onSave: (risk: RiskParams) => Promise<void>;
}

const DEFAULT_RISK: RiskParams = {
  max_daily_loss_inr: 5000,
  max_positions: 10,
  max_lots_per_order: 5,
  kill_switch_loss_inr: 10000,
  kill_switch_enabled: true,
};

export function RiskTab({ risk, onSave }: RiskTabProps) {
  const [form, setForm] = useState<RiskParams>(risk || DEFAULT_RISK);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (risk) setForm(risk);
  }, [risk]);

  const handleSave = async () => {
    setSaving(true);
    try {
      await onSave(form);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="cosmic-card p-5">
        <h3 className="text-star-white font-semibold mb-4 flex items-center gap-2">
          <ShieldAlert size={16} className="text-nova-cyan" />
          Risk Management
        </h3>
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <label className="text-moonlight text-sm">Max Daily Loss (INR)</label>
            <input
              type="number"
              value={form.max_daily_loss_inr}
              onChange={(e) => setForm({ ...form, max_daily_loss_inr: Number(e.target.value) })}
              className="w-32 bg-cosmic-dark/50 border border-cosmic-border rounded-lg px-3 py-2 text-star-white text-sm text-right focus:outline-none focus:border-nova-cyan/50"
            />
          </div>
          <div className="flex items-center justify-between">
            <label className="text-moonlight text-sm">Max Open Positions</label>
            <input
              type="number"
              value={form.max_positions}
              onChange={(e) => setForm({ ...form, max_positions: Number(e.target.value) })}
              className="w-32 bg-cosmic-dark/50 border border-cosmic-border rounded-lg px-3 py-2 text-star-white text-sm text-right focus:outline-none focus:border-nova-cyan/50"
            />
          </div>
          <div className="flex items-center justify-between">
            <label className="text-moonlight text-sm">Max Lots per Order</label>
            <input
              type="number"
              value={form.max_lots_per_order}
              onChange={(e) => setForm({ ...form, max_lots_per_order: Number(e.target.value) })}
              className="w-32 bg-cosmic-dark/50 border border-cosmic-border rounded-lg px-3 py-2 text-star-white text-sm text-right focus:outline-none focus:border-nova-cyan/50"
            />
          </div>
          <div className="border-t border-cosmic-border my-4" />
          <div className="flex items-center justify-between">
            <label className="text-moonlight text-sm">Kill Switch Threshold (INR)</label>
            <input
              type="number"
              value={form.kill_switch_loss_inr}
              onChange={(e) => setForm({ ...form, kill_switch_loss_inr: Number(e.target.value) })}
              className="w-32 bg-cosmic-dark/50 border border-cosmic-border rounded-lg px-3 py-2 text-star-white text-sm text-right focus:outline-none focus:border-nova-cyan/50"
            />
          </div>
          <div className="flex items-center justify-between">
            <label className="text-moonlight text-sm">Kill Switch Enabled</label>
            <button
              onClick={() => setForm({ ...form, kill_switch_enabled: !form.kill_switch_enabled })}
              className={`w-12 h-6 rounded-full transition-colors relative ${
                form.kill_switch_enabled ? "bg-nova-cyan" : "bg-cosmic-border"
              }`}
            >
              <div
                className={`w-5 h-5 bg-star-white rounded-full absolute top-0.5 transition-transform ${
                  form.kill_switch_enabled ? "translate-x-6" : "translate-x-0.5"
                }`}
              />
            </button>
          </div>
        </div>
      </div>
      <button
        onClick={handleSave}
        disabled={saving}
        className="w-full py-2.5 rounded-lg font-medium text-sm transition-all bg-nova-cyan/20 text-nova-cyan border border-nova-cyan/30 hover:bg-nova-cyan/30 disabled:opacity-40"
      >
        {saving ? "Saving..." : "Save Risk Settings"}
      </button>
    </div>
  );
}
