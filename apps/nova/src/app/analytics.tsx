import { createFileRoute } from "@tanstack/react-router";
import { BarChart3 } from "lucide-react";

export const Route = createFileRoute("/analytics")({
  component: AnalyticsPage,
});

function AnalyticsPage() {
  return (
    <div>
      <div className="flex items-center gap-3 mb-6">
        <BarChart3 size={22} className="text-nova-cyan" />
        <h1 className="text-2xl font-bold text-star-white">Analytics</h1>
      </div>
      <div className="cosmic-card p-8 text-center">
        <p className="text-moonlight">
          Screener, IV surface &amp; Greeks — coming in Phase 2
        </p>
        <p className="mt-2 text-dim text-sm">
          OI spurts · PCR extremes · IV rank · 3D IV surface · Portfolio Greeks
        </p>
      </div>
    </div>
  );
}
