import { useState, useEffect, useCallback } from "react";
import { createFileRoute } from "@tanstack/react-router";
import {
  Settings,
  Key,
  ShieldAlert,
  Brain,
  Palette,
  Bell,
  Database,
} from "lucide-react";
import { ApiKeysTab } from "@/components/settings/api-keys-tab";
import { RiskTab } from "@/components/settings/risk-tab";
import { LLMTab } from "@/components/settings/llm-tab";
import { UITab } from "@/components/settings/ui-tab";
import { NotificationsTab } from "@/components/settings/notifications-tab";
import { DataImportTab } from "@/components/settings/data-import-tab";
import { useSettingsStore } from "@/stores/settings-store";
import type {
  SettingsResponse,
  RiskParams,
  LLMConfig,
  NotificationConfig,
  ConnectionTestResult,
} from "@/lib/types";

export const Route = createFileRoute("/settings")({
  component: SettingsPage,
});

const TABS = [
  { id: "api-keys", label: "API Keys", icon: Key },
  { id: "risk", label: "Risk", icon: ShieldAlert },
  { id: "llm", label: "LLM", icon: Brain },
  { id: "ui", label: "UI", icon: Palette },
  { id: "notifications", label: "Alerts", icon: Bell },
  { id: "data-import", label: "Data", icon: Database },
] as const;

type TabId = (typeof TABS)[number]["id"];

function SettingsPage() {
  const [activeTab, setActiveTab] = useState<TabId>("api-keys");
  const [settings, setSettings] = useState<SettingsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const { setServerSettings } = useSettingsStore();

  const fetchSettings = useCallback(async () => {
    try {
      const resp = await fetch("/api/settings", { credentials: "include" });
      if (resp.ok) {
        const data: SettingsResponse = await resp.json();
        setSettings(data);
        setServerSettings(data);
      }
    } catch {
      // ignore
    } finally {
      setLoading(false);
    }
  }, [setServerSettings]);

  useEffect(() => {
    fetchSettings();
  }, [fetchSettings]);

  const saveApiKeys = async (keys: Record<string, string>) => {
    const resp = await fetch("/api/settings/api-keys", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify(keys),
    });
    if (resp.ok) await fetchSettings();
  };

  const saveRisk = async (risk: RiskParams) => {
    const resp = await fetch("/api/settings/risk", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify(risk),
    });
    if (resp.ok) await fetchSettings();
  };

  const saveLLM = async (llm: LLMConfig) => {
    const resp = await fetch("/api/settings/llm", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify(llm),
    });
    if (resp.ok) await fetchSettings();
  };

  const saveNotifications = async (notifications: NotificationConfig) => {
    const resp = await fetch("/api/settings/notifications", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify(notifications),
    });
    if (resp.ok) await fetchSettings();
  };

  const testConnection = async (provider: string): Promise<ConnectionTestResult> => {
    try {
      const resp = await fetch("/api/settings/test-connection", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ provider }),
      });
      if (resp.ok) return await resp.json();
      return { ok: false, latency_ms: 0, error: `HTTP ${resp.status}` };
    } catch (e) {
      return { ok: false, latency_ms: 0, error: String(e) };
    }
  };

  return (
    <div>
      <div className="flex items-center gap-3 mb-6">
        <Settings size={22} className="text-nova-cyan" />
        <h1 className="text-2xl font-bold text-star-white">Settings</h1>
      </div>

      {/* Tab navigation */}
      <div className="flex gap-1 mb-6 overflow-x-auto pb-1">
        {TABS.map((tab) => {
          const Icon = tab.icon;
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`flex items-center gap-2 px-4 py-2.5 rounded-lg text-sm font-medium transition-all whitespace-nowrap ${
                activeTab === tab.id
                  ? "bg-nova-cyan/15 text-nova-cyan border border-nova-cyan/30"
                  : "text-moonlight hover:text-star-white hover:bg-cosmic-dark/50 border border-transparent"
              }`}
            >
              <Icon size={15} />
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* Tab content */}
      {loading ? (
        <div className="cosmic-card p-12 text-center">
          <p className="text-moonlight animate-pulse">Loading settings...</p>
        </div>
      ) : (
        <div>
          {activeTab === "api-keys" && (
            <ApiKeysTab
              apiKeysConfigured={settings?.api_keys_configured || {}}
              onSave={saveApiKeys}
            />
          )}
          {activeTab === "risk" && (
            <RiskTab risk={settings?.risk || null} onSave={saveRisk} />
          )}
          {activeTab === "llm" && (
            <LLMTab
              llm={settings?.llm || null}
              onSave={saveLLM}
              onTestConnection={testConnection}
            />
          )}
          {activeTab === "ui" && <UITab />}
          {activeTab === "notifications" && (
            <NotificationsTab
              notifications={settings?.notifications || null}
              onSave={saveNotifications}
            />
          )}
          {activeTab === "data-import" && <DataImportTab />}
        </div>
      )}
    </div>
  );
}
