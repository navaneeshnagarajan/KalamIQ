import { lazy, Suspense } from "react";
import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { z } from "zod";
import { BarChart3 } from "lucide-react";
import { useAnalyticsStore, type AnalyticsTab } from "@/stores/analytics-store";
import { PortfolioGreeks } from "@/components/analytics/portfolio-greeks";
import { PnLHeatmap } from "@/components/analytics/pnl-heatmap";

// Code-split the heavier components
const ScreenerGrid = lazy(() =>
  import("@/components/analytics/screener-grid").then((m) => ({
    default: m.ScreenerGrid,
  })),
);
const IVSurface = lazy(() =>
  import("@/components/analytics/iv-surface").then((m) => ({
    default: m.IVSurface,
  })),
);
const PayoffDiagram = lazy(() =>
  import("@/components/analytics/payoff-diagram").then((m) => ({
    default: m.PayoffDiagram,
  })),
);
const RegimeGauge = lazy(() =>
  import("@/components/analytics/regime-gauge").then((m) => ({
    default: m.RegimeGauge,
  })),
);

// URL search params schema
const searchSchema = z.object({
  tab: z
    .enum(["screener", "iv-surface", "payoff", "greeks", "regime"])
    .optional()
    .default("screener"),
});

export const Route = createFileRoute("/analytics")({
  component: AnalyticsPage,
  validateSearch: searchSchema,
});

const TABS: Array<{ id: AnalyticsTab; label: string }> = [
  { id: "screener", label: "Screener" },
  { id: "iv-surface", label: "IV Surface" },
  { id: "payoff", label: "Payoff Builder" },
  { id: "greeks", label: "Portfolio Greeks" },
  { id: "regime", label: "Market Regime" },
];

const UNDERLYINGS = ["NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY"];

function TabBar({
  active,
  onChange,
}: {
  active: AnalyticsTab;
  onChange: (tab: AnalyticsTab) => void;
}) {
  return (
    <div className="flex gap-1 border-b border-cosmic-border overflow-x-auto">
      {TABS.map((tab) => (
        <button
          key={tab.id}
          onClick={() => onChange(tab.id)}
          className={`px-4 py-2.5 text-sm font-medium whitespace-nowrap transition-colors relative ${
            active === tab.id
              ? "text-nova-cyan"
              : "text-moonlight hover:text-star-white"
          }`}
        >
          {tab.label}
          {active === tab.id && (
            <span
              className="absolute bottom-0 left-0 right-0 h-0.5 rounded-full"
              style={{
                background:
                  "linear-gradient(90deg, transparent, #00e5ff, transparent)",
              }}
            />
          )}
        </button>
      ))}
    </div>
  );
}

function TabSkeleton() {
  return (
    <div className="space-y-4 animate-pulse">
      <div className="cosmic-card p-4 h-40 bg-void/50" />
      <div className="cosmic-card p-4 h-24 bg-void/50" />
    </div>
  );
}

function GreeksTabContent() {
  const portfolioGreeks = useAnalyticsStore((s) => s.portfolioGreeks);
  return (
    <div className="space-y-4">
      <PortfolioGreeks />
      {portfolioGreeks?.scenarios && portfolioGreeks.scenarios.length > 0 && (
        <PnLHeatmap scenarios={portfolioGreeks.scenarios} />
      )}
    </div>
  );
}

function AnalyticsPage() {
  const navigate = useNavigate({ from: "/analytics" });
  const { tab } = Route.useSearch();
  const { underlying, setUnderlying, setTab } = useAnalyticsStore();

  // Keep URL and store in sync
  const activeTab = (tab as AnalyticsTab) ?? "screener";

  const handleTabChange = (newTab: AnalyticsTab) => {
    setTab(newTab);
    void navigate({ search: { tab: newTab } });
  };

  return (
    <div className="space-y-4">
      {/* Page header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <BarChart3 size={22} className="text-nova-cyan" />
          <h1 className="text-2xl font-bold text-star-white">Analytics</h1>
        </div>

        {/* Symbol selector */}
        <div className="flex items-center gap-2">
          <span className="text-moonlight text-sm">Underlying:</span>
          <div className="flex rounded-lg border border-cosmic-border overflow-hidden">
            {UNDERLYINGS.map((sym) => (
              <button
                key={sym}
                onClick={() => setUnderlying(sym)}
                className={`px-3 py-1.5 text-sm transition-colors ${
                  underlying === sym
                    ? "bg-nova-cyan/20 text-nova-cyan"
                    : "text-moonlight hover:text-star-white"
                }`}
              >
                {sym}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Tabs */}
      <TabBar active={activeTab} onChange={handleTabChange} />

      {/* Tab content */}
      <div className="min-h-96">
        <Suspense fallback={<TabSkeleton />}>
          {activeTab === "screener" && <ScreenerGrid />}
          {activeTab === "iv-surface" && <IVSurface />}
          {activeTab === "payoff" && <PayoffDiagram />}
          {activeTab === "greeks" && <GreeksTabContent />}
          {activeTab === "regime" && <RegimeGauge />}
        </Suspense>
      </div>
    </div>
  );
}
