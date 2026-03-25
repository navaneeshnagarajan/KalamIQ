import { createFileRoute } from "@tanstack/react-router";
import { Settings } from "lucide-react";

export const Route = createFileRoute("/settings")({
  component: SettingsPage,
});

function SettingsPage() {
  return (
    <div>
      <div className="flex items-center gap-3 mb-6">
        <Settings size={22} className="text-nova-cyan" />
        <h1 className="text-2xl font-bold text-star-white">Settings</h1>
      </div>
      <div className="cosmic-card p-8 text-center">
        <p className="text-moonlight">
          Configuration &amp; preferences — coming in Phase 2
        </p>
        <p className="mt-2 text-dim text-sm">
          OpenAlgo API key · Broker config · Risk params · LLM provider
        </p>
      </div>
    </div>
  );
}
