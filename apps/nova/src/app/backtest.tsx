import { useQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import { FlaskConical, CheckSquare, Square } from "lucide-react";
import { api } from "@/lib/api-client";
import { useBacktestStore } from "@/stores/backtest-store";
import { BacktestForm } from "@/components/backtest/backtest-form";
import { BacktestResults } from "@/components/backtest/backtest-results";
import { BacktestCompare } from "@/components/backtest/backtest-compare";
import type { BacktestListItem, BacktestStatus } from "@/lib/types";

export const Route = createFileRoute("/backtest")({
  component: BacktestPage,
});

interface BacktestListResponse {
  runs: BacktestListItem[];
}

const STATUS_STYLES: Record<
  BacktestStatus,
  { label: string; className: string }
> = {
  queued: {
    label: "Queued",
    className: "text-moonlight border-moonlight/30 bg-moonlight/5",
  },
  running: {
    label: "Running",
    className: "text-nova-cyan border-nova-cyan/30 bg-nova-cyan/10",
  },
  complete: {
    label: "Done",
    className: "text-profit border-profit/30 bg-profit/10",
  },
  failed: { label: "Failed", className: "text-loss border-loss/30 bg-loss/10" },
};

function RunListItem({
  run,
  isSelected,
  isViewed,
  onSelect,
  onView,
}: {
  run: BacktestListItem;
  isSelected: boolean;
  isViewed: boolean;
  onSelect: () => void;
  onView: () => void;
}) {
  const s = STATUS_STYLES[run.status];
  return (
    <div
      className={`flex items-start gap-2 p-3 rounded-lg border cursor-pointer transition-colors ${
        isViewed
          ? "border-nova-cyan/40 bg-nova-cyan/5"
          : "border-cosmic-border hover:border-cosmic-border/80 hover:bg-void/60"
      }`}
      onClick={onView}
    >
      {/* Checkbox for comparison */}
      <button
        onClick={(e) => {
          e.stopPropagation();
          onSelect();
        }}
        className="mt-0.5 text-moonlight hover:text-nova-cyan transition-colors shrink-0"
      >
        {isSelected ? (
          <CheckSquare size={15} className="text-nova-cyan" />
        ) : (
          <Square size={15} />
        )}
      </button>

      <div className="flex-1 min-w-0">
        <div className="flex items-center justify-between gap-2">
          <p className="text-star-white text-sm font-medium truncate">
            {run.strategy_id} · {run.symbol}
          </p>
          <span
            className={`shrink-0 text-xs px-2 py-0.5 rounded border ${s.className}`}
          >
            {s.label}
          </span>
        </div>
        <p className="text-moonlight text-xs mt-0.5">
          {run.from_date} → {run.to_date}
        </p>
        {run.total_pnl !== undefined && (
          <p
            className={`text-xs font-price font-bold mt-0.5 ${run.total_pnl >= 0 ? "text-profit" : "text-loss"}`}
          >
            {run.total_pnl >= 0 ? "+" : ""}₹
            {run.total_pnl.toLocaleString("en-IN", {
              maximumFractionDigits: 0,
            })}
          </p>
        )}
      </div>
    </div>
  );
}

function BacktestPage() {
  const {
    selectedRunIds,
    viewedRunId,
    toggleRunSelection,
    setViewedRunId,
    clearSelection,
  } = useBacktestStore();

  const { data } = useQuery<BacktestListResponse>({
    queryKey: ["backtest-runs"],
    queryFn: () => api.get<BacktestListResponse>("/backtest/runs"),
    refetchInterval: 5_000,
    staleTime: 4_000,
  });

  const runs = data?.runs ?? [];
  const showCompare = selectedRunIds.length >= 2;

  return (
    <div className="space-y-4">
      {/* Page header */}
      <div className="flex items-center gap-3">
        <FlaskConical size={22} className="text-nova-cyan" />
        <h1 className="text-2xl font-bold text-star-white">Backtest Lab</h1>
      </div>

      <div className="flex gap-4">
        {/* Left panel: form + runs list */}
        <div className="w-80 shrink-0 space-y-4">
          {/* Form */}
          <div className="cosmic-card p-4">
            <p className="text-moonlight text-xs mb-3 font-medium">
              Configure Backtest
            </p>
            <BacktestForm />
          </div>

          {/* Recent runs */}
          <div className="cosmic-card p-4">
            <div className="flex items-center justify-between mb-3">
              <p className="text-moonlight text-xs font-medium">
                Recent Runs ({runs.length})
              </p>
              {selectedRunIds.length > 0 && (
                <button
                  onClick={clearSelection}
                  className="text-moonlight text-xs hover:text-star-white transition-colors"
                >
                  Clear ({selectedRunIds.length})
                </button>
              )}
            </div>

            {runs.length === 0 ? (
              <p className="text-moonlight text-xs text-center py-4">
                No runs yet. Configure and run a backtest above.
              </p>
            ) : (
              <div className="space-y-2 max-h-96 overflow-y-auto">
                {runs.map((run) => (
                  <RunListItem
                    key={run.id}
                    run={run}
                    isSelected={selectedRunIds.includes(run.id)}
                    isViewed={viewedRunId === run.id}
                    onSelect={() => toggleRunSelection(run.id)}
                    onView={() => setViewedRunId(run.id)}
                  />
                ))}
              </div>
            )}

            {selectedRunIds.length >= 2 && (
              <p className="text-nova-cyan text-xs text-center mt-3">
                {selectedRunIds.length} runs selected — compare view active
              </p>
            )}
          </div>
        </div>

        {/* Right panel: results or compare */}
        <div className="flex-1 min-w-0">
          {showCompare ? (
            <BacktestCompare runIds={selectedRunIds} />
          ) : viewedRunId ? (
            <BacktestResults runId={viewedRunId} />
          ) : (
            <div className="cosmic-card p-12 text-center">
              <FlaskConical
                size={40}
                className="text-moonlight mx-auto mb-4 opacity-40"
              />
              <p className="text-moonlight">
                Run a backtest or select a past run to view results
              </p>
              <p className="text-moonlight text-sm mt-2 opacity-60">
                Select 2+ runs for side-by-side comparison
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
