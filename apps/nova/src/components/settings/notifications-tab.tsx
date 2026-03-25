import { useState, useEffect } from "react";
import { Bell } from "lucide-react";
import type { NotificationConfig } from "@/lib/types";

interface NotificationsTabProps {
  notifications: NotificationConfig | null;
  onSave: (notifications: NotificationConfig) => Promise<void>;
}

const DEFAULT_NOTIFICATIONS: NotificationConfig = {
  telegram_enabled: false,
  browser_push_enabled: false,
  sound_enabled: true,
  trade_alerts: true,
  strategy_alerts: true,
  kill_switch_alerts: true,
};

function Toggle({
  checked,
  onChange,
}: {
  checked: boolean;
  onChange: (v: boolean) => void;
}) {
  return (
    <button
      onClick={() => onChange(!checked)}
      className={`w-12 h-6 rounded-full transition-colors relative ${
        checked ? "bg-nova-cyan" : "bg-cosmic-border"
      }`}
    >
      <div
        className={`w-5 h-5 bg-star-white rounded-full absolute top-0.5 transition-transform ${
          checked ? "translate-x-6" : "translate-x-0.5"
        }`}
      />
    </button>
  );
}

export function NotificationsTab({ notifications, onSave }: NotificationsTabProps) {
  const [form, setForm] = useState<NotificationConfig>(notifications || DEFAULT_NOTIFICATIONS);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (notifications) setForm(notifications);
  }, [notifications]);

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
          <Bell size={16} className="text-nova-cyan" />
          Channels
        </h3>
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <label className="text-moonlight text-sm">Telegram Alerts</label>
            <Toggle
              checked={form.telegram_enabled}
              onChange={(v) => setForm({ ...form, telegram_enabled: v })}
            />
          </div>
          <div className="flex items-center justify-between">
            <label className="text-moonlight text-sm">Browser Push Notifications</label>
            <Toggle
              checked={form.browser_push_enabled}
              onChange={(v) => setForm({ ...form, browser_push_enabled: v })}
            />
          </div>
          <div className="flex items-center justify-between">
            <label className="text-moonlight text-sm">Sound Effects</label>
            <Toggle
              checked={form.sound_enabled}
              onChange={(v) => setForm({ ...form, sound_enabled: v })}
            />
          </div>
        </div>
      </div>

      <div className="cosmic-card p-5">
        <h3 className="text-star-white font-semibold mb-4">Alert Types</h3>
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <label className="text-moonlight text-sm pl-4">Trade Execution Alerts</label>
            <Toggle
              checked={form.trade_alerts}
              onChange={(v) => setForm({ ...form, trade_alerts: v })}
            />
          </div>
          <div className="flex items-center justify-between">
            <label className="text-moonlight text-sm pl-4">Strategy Signal Alerts</label>
            <Toggle
              checked={form.strategy_alerts}
              onChange={(v) => setForm({ ...form, strategy_alerts: v })}
            />
          </div>
          <div className="flex items-center justify-between">
            <label className="text-moonlight text-sm pl-4">Kill Switch Alerts</label>
            <Toggle
              checked={form.kill_switch_alerts}
              onChange={(v) => setForm({ ...form, kill_switch_alerts: v })}
            />
          </div>
        </div>
      </div>

      <button
        onClick={handleSave}
        disabled={saving}
        className="w-full py-2.5 rounded-lg font-medium text-sm transition-all bg-nova-cyan/20 text-nova-cyan border border-nova-cyan/30 hover:bg-nova-cyan/30 disabled:opacity-40"
      >
        {saving ? "Saving..." : "Save Notification Settings"}
      </button>
    </div>
  );
}
