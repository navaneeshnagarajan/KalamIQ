import { useState, useEffect } from "react";
import { Brain, Check, X, Loader2 } from "lucide-react";
import type { LLMConfig, ConnectionTestResult } from "@/lib/types";

interface LLMTabProps {
  llm: LLMConfig | null;
  onSave: (llm: LLMConfig) => Promise<void>;
  onTestConnection: (provider: string) => Promise<ConnectionTestResult>;
}

const PROVIDERS = [
  { value: "claude", label: "Claude (Anthropic)" },
  { value: "lmstudio", label: "LM Studio (Local)" },
  { value: "openclaw", label: "OpenClaw (Local)" },
  { value: "openai", label: "OpenAI" },
  { value: "gemini", label: "Google Gemini" },
  { value: "grok", label: "Grok (xAI)" },
  { value: "ollama", label: "Ollama (Local)" },
  { value: "auto", label: "Auto Router" },
];

const DEFAULT_LLM: LLMConfig = {
  default_provider: "claude",
  claude_model: "claude-sonnet-4-20250514",
  lmstudio_endpoint: "http://127.0.0.1:1234/v1",
  lmstudio_model: "qwen3-8b",
  openclaw_endpoint: "http://127.0.0.1:18789",
  openai_model: "gpt-4o-mini",
  gemini_model: "gemini-2.0-flash",
  grok_model: "grok-3-mini",
  ollama_endpoint: "http://127.0.0.1:11434/v1",
  ollama_model: "qwen3:8b",
  auto_router_enabled: false,
};

export function LLMTab({ llm, onSave, onTestConnection }: LLMTabProps) {
  const [form, setForm] = useState<LLMConfig>(llm || DEFAULT_LLM);
  const [saving, setSaving] = useState(false);
  const [testResults, setTestResults] = useState<Record<string, ConnectionTestResult>>({});
  const [testing, setTesting] = useState<string | null>(null);

  useEffect(() => {
    if (llm) setForm(llm);
  }, [llm]);

  const handleSave = async () => {
    setSaving(true);
    try {
      await onSave(form);
    } finally {
      setSaving(false);
    }
  };

  const handleTest = async (provider: string) => {
    setTesting(provider);
    try {
      const result = await onTestConnection(provider);
      setTestResults((prev) => ({ ...prev, [provider]: result }));
    } finally {
      setTesting(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="cosmic-card p-5">
        <h3 className="text-star-white font-semibold mb-4 flex items-center gap-2">
          <Brain size={16} className="text-nova-cyan" />
          Default Provider
        </h3>
        <select
          value={form.default_provider}
          onChange={(e) => setForm({ ...form, default_provider: e.target.value })}
          className="w-full bg-cosmic-dark/50 border border-cosmic-border rounded-lg px-3 py-2 text-star-white text-sm focus:outline-none focus:border-nova-cyan/50"
        >
          {PROVIDERS.map((p) => (
            <option key={p.value} value={p.value}>
              {p.label}
            </option>
          ))}
        </select>
      </div>

      {/* Provider-specific configs */}
      {[
        { key: "claude", label: "Claude", model: "claude_model", modelField: true },
        { key: "lmstudio", label: "LM Studio", model: "lmstudio_model", endpoint: "lmstudio_endpoint", modelField: true },
        { key: "openclaw", label: "OpenClaw", endpoint: "openclaw_endpoint" },
        { key: "openai", label: "OpenAI", model: "openai_model", modelField: true },
        { key: "gemini", label: "Gemini", model: "gemini_model", modelField: true },
        { key: "grok", label: "Grok", model: "grok_model", modelField: true },
        { key: "ollama", label: "Ollama", model: "ollama_model", endpoint: "ollama_endpoint", modelField: true },
      ].map((provider) => (
        <div key={provider.key} className="cosmic-card p-5">
          <div className="flex items-center justify-between mb-3">
            <h4 className="text-moonlight font-medium text-sm">{provider.label}</h4>
            <button
              onClick={() => handleTest(provider.key)}
              disabled={testing === provider.key}
              className="text-xs px-3 py-1 rounded-md bg-cosmic-dark/50 border border-cosmic-border text-moonlight hover:text-nova-cyan hover:border-nova-cyan/30 transition-colors disabled:opacity-40"
            >
              {testing === provider.key ? (
                <Loader2 size={12} className="animate-spin inline mr-1" />
              ) : null}
              Test
            </button>
          </div>
          <div className="space-y-2">
            {provider.endpoint && (
              <input
                type="url"
                placeholder="Endpoint URL"
                value={(form as unknown as Record<string, unknown>)[provider.endpoint] as string || ""}
                onChange={(e) => setForm({ ...form, [provider.endpoint!]: e.target.value })}
                className="w-full bg-cosmic-dark/50 border border-cosmic-border rounded-lg px-3 py-2 text-star-white text-sm placeholder:text-dim focus:outline-none focus:border-nova-cyan/50"
              />
            )}
            {provider.modelField && provider.model && (
              <input
                type="text"
                placeholder="Model name"
                value={(form as unknown as Record<string, unknown>)[provider.model] as string || ""}
                onChange={(e) => setForm({ ...form, [provider.model!]: e.target.value })}
                className="w-full bg-cosmic-dark/50 border border-cosmic-border rounded-lg px-3 py-2 text-star-white text-sm placeholder:text-dim focus:outline-none focus:border-nova-cyan/50"
              />
            )}
          </div>
          {testResults[provider.key] && (
            <div className={`mt-2 text-xs flex items-center gap-1 ${testResults[provider.key].ok ? "text-green-400" : "text-red-400"}`}>
              {testResults[provider.key].ok ? <Check size={12} /> : <X size={12} />}
              {testResults[provider.key].ok
                ? `Connected (${testResults[provider.key].latency_ms}ms)`
                : testResults[provider.key].error || "Connection failed"}
            </div>
          )}
        </div>
      ))}

      <div className="cosmic-card p-5">
        <div className="flex items-center justify-between">
          <label className="text-moonlight text-sm">Auto Router</label>
          <button
            onClick={() => setForm({ ...form, auto_router_enabled: !form.auto_router_enabled })}
            className={`w-12 h-6 rounded-full transition-colors relative ${
              form.auto_router_enabled ? "bg-nova-cyan" : "bg-cosmic-border"
            }`}
          >
            <div
              className={`w-5 h-5 bg-star-white rounded-full absolute top-0.5 transition-transform ${
                form.auto_router_enabled ? "translate-x-6" : "translate-x-0.5"
              }`}
            />
          </button>
        </div>
      </div>

      <button
        onClick={handleSave}
        disabled={saving}
        className="w-full py-2.5 rounded-lg font-medium text-sm transition-all bg-nova-cyan/20 text-nova-cyan border border-nova-cyan/30 hover:bg-nova-cyan/30 disabled:opacity-40"
      >
        {saving ? "Saving..." : "Save LLM Settings"}
      </button>
    </div>
  );
}
