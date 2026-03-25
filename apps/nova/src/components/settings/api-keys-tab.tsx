import { useState } from "react";
import { Shield, Check, X } from "lucide-react";

interface ApiKeysTabProps {
  apiKeysConfigured: Record<string, boolean>;
  onSave: (keys: Record<string, string>) => Promise<void>;
}

const KEY_SECTIONS = [
  {
    title: "OpenAlgo",
    fields: [
      { key: "openalgo_host", label: "Host URL", type: "url", placeholder: "http://127.0.0.1:5000" },
      { key: "openalgo_api_key", label: "API Key", type: "password", placeholder: "Enter OpenAlgo API key" },
    ],
  },
  {
    title: "Dhan",
    fields: [
      { key: "dhan_access_token", label: "Access Token", type: "password", placeholder: "Enter Dhan access token" },
    ],
  },
  {
    title: "Telegram",
    fields: [
      { key: "telegram_bot_token", label: "Bot Token", type: "password", placeholder: "Enter Telegram bot token" },
      { key: "telegram_chat_id", label: "Chat ID", type: "text", placeholder: "Enter chat ID" },
    ],
  },
  {
    title: "LLM Providers",
    fields: [
      { key: "anthropic_api_key", label: "Claude API Key", type: "password", placeholder: "sk-ant-..." },
      { key: "openai_api_key", label: "OpenAI API Key", type: "password", placeholder: "sk-..." },
      { key: "gemini_api_key", label: "Gemini API Key", type: "password", placeholder: "Enter Gemini API key" },
      { key: "grok_api_key", label: "Grok API Key", type: "password", placeholder: "Enter Grok API key" },
    ],
  },
  {
    title: "MCP Server",
    fields: [
      { key: "mcp_api_key", label: "MCP API Key", type: "password", placeholder: "Key for external AI agents" },
    ],
  },
];

export function ApiKeysTab({ apiKeysConfigured, onSave }: ApiKeysTabProps) {
  const [values, setValues] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);

  const handleChange = (key: string, value: string) => {
    setValues((prev) => ({ ...prev, [key]: value }));
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      await onSave(values);
      setValues({});
    } finally {
      setSaving(false);
    }
  };

  const hasChanges = Object.values(values).some((v) => v.length > 0);

  return (
    <div className="space-y-6">
      {KEY_SECTIONS.map((section) => (
        <div key={section.title} className="cosmic-card p-5">
          <h3 className="text-star-white font-semibold mb-4 flex items-center gap-2">
            <Shield size={16} className="text-nova-cyan" />
            {section.title}
          </h3>
          <div className="space-y-3">
            {section.fields.map((field) => (
              <div key={field.key} className="flex items-center gap-3">
                <div className="flex-shrink-0 w-5">
                  {apiKeysConfigured[field.key] ? (
                    <Check size={16} className="text-green-400" />
                  ) : (
                    <X size={16} className="text-dim" />
                  )}
                </div>
                <label className="w-36 text-moonlight text-sm flex-shrink-0">
                  {field.label}
                </label>
                <input
                  type={field.type}
                  placeholder={field.placeholder}
                  value={values[field.key] || ""}
                  onChange={(e) => handleChange(field.key, e.target.value)}
                  className="flex-1 bg-cosmic-dark/50 border border-cosmic-border rounded-lg px-3 py-2 text-star-white text-sm placeholder:text-dim focus:outline-none focus:border-nova-cyan/50 transition-colors"
                />
              </div>
            ))}
          </div>
        </div>
      ))}
      <button
        onClick={handleSave}
        disabled={!hasChanges || saving}
        className="w-full py-2.5 rounded-lg font-medium text-sm transition-all bg-nova-cyan/20 text-nova-cyan border border-nova-cyan/30 hover:bg-nova-cyan/30 disabled:opacity-40 disabled:cursor-not-allowed"
      >
        {saving ? "Saving..." : "Update API Keys"}
      </button>
    </div>
  );
}
