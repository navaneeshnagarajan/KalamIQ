import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import {
  Zap,
  Play,
  Square,
  Trash2,
  ArrowUpDown,
  Trophy,
  FlaskConical,
  Settings2,
  Loader2,
} from "lucide-react";
import { api } from "@/lib/api-client";
import { useOptimizeStore } from "@/stores/optimize-store";
import type {
  OptimizeRun,
  OptimizeExperiment,
  OptimizeListResponse,
  OptimizeExperimentsResponse,
  OptimizeStatus,
  MutationMode,
  BacktestStats,
} from "@/lib/types";

export const Route = createFileRoute("/optimize")({
  component: OptimizePage,
});

const STATUS_STYLES: Record<
  OptimizeStatus,
  { label: string; className: string }
> = {
  pending: {
    label: "Pending",
    className: "text-moonlight border-moonlight/30 bg-moonlight/5",
  },
  running: {
    label: "Running",
    className: "text-nova-cyan border-nova-cyan/30 bg-nova-cyan/10",
  },
  converged: {
    label: "Converged",
    className: "text-profit border-profit/30 bg-profit/10",
  },
  stopped: {
    label: "Stopped",
    className: "text-amber-400 border-amber-400/30 bg-amber-400/10",
  },
  failed: { label: "Failed", className: "text-loss border-loss/30 bg-loss/10" },
};

const MUTATION_LABELS: Record<MutationMode, string> = {
  random: "Random Search",
  grid: "Grid Search",
  llm: "LLM-Guided",
};

const STRATEGY_OPTIONS = [
  { value: "straddle", label: "ATM Short Straddle" },
  { value: "strangle", label: "OI-Based Strangle" },
  { value: "orb_scalp", label: "ORB Scalper" },
];

const EXAMPLE_PROGRAM = `Optimize straddle for NIFTY.
Maximize sharpe ratio.
Keep max_drawdown under 5%.
Keep win_rate above 50%.
Test roll_threshold_pct from 0.002 to 0.02.`;

// ── Run List Item ──────────────────────────────────────────────

function RunListItem({
  run,
  isViewed,
  onView,
  onDelete,
}: {
  run: OptimizeRun;
  isViewed: boolean;
  onView: () => void;
  onDelete: () => void;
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
      <div className="flex-1 min-w-0">
        <div className="flex items-center justify-between gap-2">
          <p className="text-star-white text-sm font-medium truncate">
            {run.strategy_id} · {run.symbol}
          </p>
          <span
            className={`text-xs px-1.5 py-0.5 rounded border shrink-0 ${s.className}`}
          >
            {s.label}
          </span>
        </div>
        <p className="text-dim text-xs mt-1 truncate">
          {run.program_text.slice(0, 60)}...
        </p>
        <div className="flex items-center gap-3 mt-1.5 text-xs text-moonlight">
          <span>{run.total_experiments} experiments</span>
          {run.best_score != null && (
            <span className="text-nova-cyan">
              best: {run.best_score.toFixed(4)}
            </span>
          )}
        </div>
      </div>
      <button
        onClick={(e) => {
          e.stopPropagation();
          onDelete();
        }}
        className="text-dim hover:text-loss transition-colors shrink-0 mt-1"
        title="Delete run"
        aria-label="Delete run"
      >
        <Trash2 size={14} />
      </button>
    </div>
  );
}

// ── Experiment Table ───────────────────────────────────────────

function ExperimentTable({ runId }: { runId: string }) {
  const [sortBy, setSortBy] = useState("score");
  const [order, setOrder] = useState("desc");

  const { data, isLoading } = useQuery({
    queryKey: ["optimize-experiments", runId, sortBy, order],
    queryFn: () =>
      api.get<OptimizeExperimentsResponse>(
        `/optimize/${runId}/experiments?sort_by=${sortBy}&order=${order}&limit=100`,
      ),
    refetchInterval: 5000,
  });

  const toggleSort = (col: string) => {
    if (sortBy === col) {
      setOrder(order === "desc" ? "asc" : "desc");
    } else {
      setSortBy(col);
      setOrder("desc");
    }
  };

  const SortHeader = ({ col, label }: { col: string; label: string }) => (
    <th className="px-3 py-2 text-left text-xs font-medium text-moonlight">
      <button
        type="button"
        className="flex items-center gap-1 cursor-pointer hover:text-star-white transition-colors"
        onClick={() => toggleSort(col)}
        aria-label={`Sort by ${label}`}
      >
        {label}
        {sortBy === col && <ArrowUpDown size={12} className="text-nova-cyan" />}
      </button>
    </th>
  );

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-12 text-moonlight">
        <Loader2 className="animate-spin mr-2" size={16} /> Loading
        experiments...
      </div>
    );
  }

  const experiments: OptimizeExperiment[] = data?.experiments ?? [];

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-cosmic-border">
            <SortHeader col="iteration" label="Iter" />
            <SortHeader col="score" label="Score" />
            <th className="px-3 py-2 text-left text-xs font-medium text-moonlight">
              Sharpe
            </th>
            <th className="px-3 py-2 text-left text-xs font-medium text-moonlight">
              DD%
            </th>
            <th className="px-3 py-2 text-left text-xs font-medium text-moonlight">
              Win%
            </th>
            <th className="px-3 py-2 text-left text-xs font-medium text-moonlight">
              PnL
            </th>
            <th className="px-3 py-2 text-left text-xs font-medium text-moonlight">
              Source
            </th>
            <th className="px-3 py-2 text-left text-xs font-medium text-moonlight">
              Status
            </th>
          </tr>
        </thead>
        <tbody>
          {experiments.map((exp) => {
            const stats = exp.stats as BacktestStats | null;
            return (
              <tr
                key={exp.id}
                className="border-b border-cosmic-border/50 hover:bg-void/40 transition-colors"
              >
                <td className="px-3 py-2 text-star-white">{exp.iteration}</td>
                <td className="px-3 py-2 text-nova-cyan font-mono">
                  {exp.score != null ? exp.score.toFixed(4) : "—"}
                </td>
                <td className="px-3 py-2 text-moonlight font-mono">
                  {stats?.sharpe_ratio?.toFixed(2) ?? "—"}
                </td>
                <td className="px-3 py-2 text-moonlight font-mono">
                  {stats?.max_drawdown != null
                    ? (stats.max_drawdown * 100).toFixed(1) + "%"
                    : "—"}
                </td>
                <td className="px-3 py-2 text-moonlight font-mono">
                  {stats?.win_rate != null
                    ? (stats.win_rate * 100).toFixed(1) + "%"
                    : "—"}
                </td>
                <td
                  className={`px-3 py-2 font-mono ${
                    stats?.total_pnl != null && stats.total_pnl >= 0
                      ? "text-profit"
                      : "text-loss"
                  }`}
                >
                  {stats?.total_pnl != null
                    ? "₹" + stats.total_pnl.toLocaleString("en-IN")
                    : "—"}
                </td>
                <td className="px-3 py-2">
                  <span
                    className={`text-xs px-1.5 py-0.5 rounded ${
                      exp.mutation_source === "llm"
                        ? "bg-nova-purple/20 text-nova-purple"
                        : exp.mutation_source === "baseline"
                          ? "bg-nova-cyan/20 text-nova-cyan"
                          : "bg-stardust text-moonlight"
                    }`}
                  >
                    {exp.mutation_source ?? "—"}
                  </span>
                </td>
                <td className="px-3 py-2">
                  <span
                    className={`text-xs ${
                      exp.status === "complete"
                        ? "text-profit"
                        : exp.status === "failed"
                          ? "text-loss"
                          : "text-moonlight"
                    }`}
                  >
                    {exp.status}
                  </span>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {experiments.length === 0 && (
        <p className="text-center text-moonlight py-8 text-sm">
          No experiments yet
        </p>
      )}
    </div>
  );
}

// ── Best Config Display ────────────────────────────────────────

function BestConfigDisplay({ run }: { run: OptimizeRun }) {
  if (!run.best_config) {
    return (
      <p className="text-center text-moonlight py-8 text-sm">
        No best config yet — optimization still running
      </p>
    );
  }

  const baseline = run.baseline_config;
  const best = run.best_config;
  const paramKeys = [
    ...new Set([...Object.keys(baseline), ...Object.keys(best)]),
  ];

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2 mb-4">
        <Trophy size={16} className="text-nova-cyan" />
        <span className="text-star-white font-medium">Best Configuration</span>
        {run.best_score != null && (
          <span className="text-nova-cyan text-sm ml-auto">
            Score: {run.best_score.toFixed(4)}
          </span>
        )}
      </div>

      <div className="space-y-1">
        {paramKeys.map((key) => {
          const baseVal = baseline[key];
          const bestVal = best[key];
          const changed = JSON.stringify(baseVal) !== JSON.stringify(bestVal);
          return (
            <div
              key={key}
              className={`flex items-center justify-between px-3 py-1.5 rounded text-sm ${
                changed ? "bg-nova-cyan/5 border border-nova-cyan/20" : ""
              }`}
            >
              <span className="text-moonlight font-mono">{key}</span>
              <div className="flex items-center gap-2">
                {changed && (
                  <span className="text-dim line-through text-xs">
                    {JSON.stringify(baseVal)}
                  </span>
                )}
                <span
                  className={
                    changed ? "text-nova-cyan font-medium" : "text-star-white"
                  }
                >
                  {JSON.stringify(bestVal)}
                </span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

// ── Main Page ──────────────────────────────────────────────────

function OptimizePage() {
  const {
    activeRun,
    setActiveRun,
    viewedRunId,
    setViewedRunId,
    formDefaults,
    setFormDefaults,
  } = useOptimizeStore();

  const [programText, setProgramText] = useState(EXAMPLE_PROGRAM);
  const [activeTab, setActiveTab] = useState<"experiments" | "config">(
    "experiments",
  );

  // Fetch run list
  const { data: runList, refetch: refetchRuns } = useQuery({
    queryKey: ["optimize-runs"],
    queryFn: () => api.get<OptimizeListResponse>("/optimize/runs"),
    refetchInterval: 5000,
  });

  // Fetch viewed run details
  const { data: viewedRun } = useQuery({
    queryKey: ["optimize-run", viewedRunId],
    queryFn: () => api.get<OptimizeRun>(`/optimize/${viewedRunId}`),
    enabled: !!viewedRunId,
    refetchInterval: viewedRunId ? 3000 : false,
  });

  // Start optimization mutation
  const startMutation = useMutation({
    mutationFn: (data: {
      program_text: string;
      strategy_id: string;
      symbol: string;
      from_date: string;
      to_date: string;
      mutation_mode: MutationMode;
      max_iterations: number;
      concurrency: number;
    }) => api.post<{ id: string; status: string }>("/optimize/run", data),
    onSuccess: (result) => {
      setActiveRun({ id: result.id, status: "pending" });
      setViewedRunId(result.id);
      void refetchRuns();
    },
  });

  // Stop mutation
  const stopMutation = useMutation({
    mutationFn: (id: string) => api.post<void>(`/optimize/${id}/stop`, {}),
    onSuccess: () => void refetchRuns(),
  });

  // Delete mutation
  const deleteMutation = useMutation({
    mutationFn: (id: string) => api.delete<void>(`/optimize/${id}`),
    onSuccess: (_result, id) => {
      if (viewedRunId === id) setViewedRunId(null);
      if (activeRun?.id === id) setActiveRun(null);
      void refetchRuns();
    },
  });

  const handleSubmit = () => {
    startMutation.mutate({
      program_text: programText,
      strategy_id: formDefaults.strategyId,
      symbol: formDefaults.symbol,
      from_date: formDefaults.fromDate,
      to_date: formDefaults.toDate,
      mutation_mode: formDefaults.mutationMode,
      max_iterations: formDefaults.maxIterations,
      concurrency: formDefaults.concurrency,
    });
  };

  const isRunning =
    viewedRun?.status === "running" || viewedRun?.status === "pending";

  const runs: OptimizeRun[] = runList?.runs ?? [];

  return (
    <div className="flex h-full">
      {/* Left panel — Form + Run list */}
      <div className="w-96 shrink-0 border-r border-cosmic-border overflow-y-auto p-4 space-y-4">
        {/* Header */}
        <div className="flex items-center gap-2">
          <Zap size={20} className="text-nova-purple" />
          <h1 className="text-lg font-bold text-star-white">
            Strategy Optimizer
          </h1>
        </div>

        {/* Program editor */}
        <div className="space-y-2">
          <label className="text-sm text-moonlight font-medium">
            Optimization Program
          </label>
          <textarea
            value={programText}
            onChange={(e) => setProgramText(e.target.value)}
            placeholder={EXAMPLE_PROGRAM}
            className="w-full h-32 px-3 py-2 rounded-lg bg-void/60 border border-cosmic-border text-star-white text-sm font-mono placeholder:text-dim resize-none focus:outline-none focus:border-nova-purple/50 transition-colors"
          />
        </div>

        {/* Config form */}
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="text-xs text-moonlight mb-1 block">
              Strategy
            </label>
            <select
              value={formDefaults.strategyId}
              onChange={(e) => setFormDefaults({ strategyId: e.target.value })}
              className="w-full px-2 py-1.5 rounded bg-void/60 border border-cosmic-border text-star-white text-sm focus:outline-none focus:border-nova-purple/50"
            >
              {STRATEGY_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="text-xs text-moonlight mb-1 block">Symbol</label>
            <input
              value={formDefaults.symbol}
              onChange={(e) => setFormDefaults({ symbol: e.target.value })}
              className="w-full px-2 py-1.5 rounded bg-void/60 border border-cosmic-border text-star-white text-sm focus:outline-none focus:border-nova-purple/50"
            />
          </div>
          <div>
            <label className="text-xs text-moonlight mb-1 block">From</label>
            <input
              type="date"
              value={formDefaults.fromDate}
              onChange={(e) => setFormDefaults({ fromDate: e.target.value })}
              className="w-full px-2 py-1.5 rounded bg-void/60 border border-cosmic-border text-star-white text-sm focus:outline-none focus:border-nova-purple/50"
            />
          </div>
          <div>
            <label className="text-xs text-moonlight mb-1 block">To</label>
            <input
              type="date"
              value={formDefaults.toDate}
              onChange={(e) => setFormDefaults({ toDate: e.target.value })}
              className="w-full px-2 py-1.5 rounded bg-void/60 border border-cosmic-border text-star-white text-sm focus:outline-none focus:border-nova-purple/50"
            />
          </div>
          <div>
            <label className="text-xs text-moonlight mb-1 block">
              Mutation Mode
            </label>
            <select
              value={formDefaults.mutationMode}
              onChange={(e) =>
                setFormDefaults({
                  mutationMode: e.target.value as MutationMode,
                })
              }
              className="w-full px-2 py-1.5 rounded bg-void/60 border border-cosmic-border text-star-white text-sm focus:outline-none focus:border-nova-purple/50"
            >
              {(Object.keys(MUTATION_LABELS) as MutationMode[]).map((mode) => (
                <option key={mode} value={mode}>
                  {MUTATION_LABELS[mode]}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="text-xs text-moonlight mb-1 block">
              Max Iterations
            </label>
            <input
              type="number"
              value={formDefaults.maxIterations}
              onChange={(e) =>
                setFormDefaults({ maxIterations: Number(e.target.value) })
              }
              min={1}
              max={200}
              className="w-full px-2 py-1.5 rounded bg-void/60 border border-cosmic-border text-star-white text-sm focus:outline-none focus:border-nova-purple/50"
            />
          </div>
        </div>

        {/* Action buttons */}
        <div className="flex gap-2">
          <button
            onClick={handleSubmit}
            disabled={startMutation.isPending || !programText.trim()}
            className="flex-1 flex items-center justify-center gap-2 px-4 py-2 rounded-lg bg-nova-purple/20 border border-nova-purple/40 text-nova-purple hover:bg-nova-purple/30 disabled:opacity-50 disabled:cursor-not-allowed transition-colors text-sm font-medium"
          >
            {startMutation.isPending ? (
              <Loader2 size={14} className="animate-spin" />
            ) : (
              <Play size={14} />
            )}
            Run Optimizer
          </button>
          {viewedRunId && isRunning && (
            <button
              onClick={() => stopMutation.mutate(viewedRunId)}
              disabled={stopMutation.isPending}
              className="flex items-center gap-1.5 px-3 py-2 rounded-lg bg-loss/10 border border-loss/30 text-loss hover:bg-loss/20 transition-colors text-sm"
            >
              <Square size={14} />
              Stop
            </button>
          )}
        </div>

        {/* Start mutation error */}
        {startMutation.isError && (
          <p className="text-loss text-xs text-center">
            Failed to start optimizer. Check your connection and try again.
          </p>
        )}

        {/* Run list */}
        <div className="space-y-2">
          <h3 className="text-sm font-medium text-moonlight">Recent Runs</h3>
          {runs.length === 0 && (
            <p className="text-dim text-xs py-4 text-center">
              No optimization runs yet
            </p>
          )}
          {runs.map((run) => (
            <RunListItem
              key={run.id}
              run={run}
              isViewed={viewedRunId === run.id}
              onView={() => setViewedRunId(run.id)}
              onDelete={() => deleteMutation.mutate(run.id)}
            />
          ))}
        </div>
      </div>

      {/* Right panel — Results */}
      <div className="flex-1 overflow-y-auto p-4">
        {!viewedRunId ? (
          <div className="flex flex-col items-center justify-center h-full text-moonlight">
            <Zap size={48} className="text-nova-purple/30 mb-4" />
            <p className="text-lg font-medium">Strategy Optimizer</p>
            <p className="text-sm text-dim mt-1">
              Write a program, run the optimizer, and find your best strategy
              configuration
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            {/* Run header */}
            {viewedRun && (
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-star-white font-bold">
                    {viewedRun.strategy_id} · {viewedRun.symbol}
                  </h2>
                  <p className="text-dim text-xs mt-0.5">
                    {viewedRun.total_experiments} experiments ·{" "}
                    {MUTATION_LABELS[viewedRun.mutation_mode]} ·{" "}
                    {viewedRun.from_date} → {viewedRun.to_date}
                  </p>
                </div>
                <span
                  className={`text-sm px-2 py-1 rounded border ${STATUS_STYLES[viewedRun.status].className}`}
                >
                  {STATUS_STYLES[viewedRun.status].label}
                  {viewedRun.status === "running" && (
                    <Loader2 size={12} className="inline ml-1 animate-spin" />
                  )}
                </span>
              </div>
            )}

            {/* Tabs */}
            <div className="flex gap-1 border-b border-cosmic-border">
              {(
                [
                  {
                    key: "experiments" as const,
                    icon: FlaskConical,
                    label: "Experiments",
                  },
                  {
                    key: "config" as const,
                    icon: Settings2,
                    label: "Best Config",
                  },
                ] as const
              ).map(({ key, icon: Icon, label }) => (
                <button
                  key={key}
                  role="tab"
                  aria-selected={activeTab === key}
                  onClick={() => setActiveTab(key)}
                  className={`flex items-center gap-1.5 px-3 py-2 text-sm font-medium border-b-2 transition-colors ${
                    activeTab === key
                      ? "border-nova-cyan text-nova-cyan"
                      : "border-transparent text-moonlight hover:text-star-white"
                  }`}
                >
                  <Icon size={14} />
                  {label}
                </button>
              ))}
            </div>

            {/* Tab content */}
            <div className="cosmic-card p-4">
              {activeTab === "experiments" && viewedRunId && (
                <ExperimentTable runId={viewedRunId} />
              )}
              {activeTab === "config" && viewedRun && (
                <BestConfigDisplay run={viewedRun} />
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
