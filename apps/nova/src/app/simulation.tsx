import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import {
  Radar,
  Play,
  Square,
  Trash2,
  Briefcase,
  Building2,
  User,
  Cpu,
  Scale,
  Minus,
  Loader2,
  Users,
  BarChart2,
  Activity,
  FileText,
  Zap,
  ChevronUp,
  ChevronDown,
} from "lucide-react";
import { api } from "@/lib/api-client";
import { useSimulationStore } from "@/stores/simulation-store";
import type {
  SimulationRun,
  SimulationStatus,
  SimulationListResponse,
  SimulationAgentsResponse,
  SimulationPredictionsResponse,
  SimulationReportResponse,
  AgentPersona,
  AgentState,
  AgentTradeRecord,
} from "@/lib/types";

export const Route = createFileRoute("/simulation")({
  component: SimulationPage,
});

// ── Constants ──────────────────────────────────────────────────

const STATUS_STYLES: Record<
  SimulationStatus,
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
  completed: {
    label: "Completed",
    className: "text-profit border-profit/30 bg-profit/10",
  },
  stopped: {
    label: "Stopped",
    className: "text-amber-400 border-amber-400/30 bg-amber-400/10",
  },
  failed: { label: "Failed", className: "text-loss border-loss/30 bg-loss/10" },
};

const PERSONA_META: Record<
  AgentPersona,
  { icon: React.ElementType; color: string; label: string }
> = {
  FII: { icon: Briefcase, color: "text-nova-purple", label: "FII" },
  DII: { icon: Building2, color: "text-nova-cyan", label: "DII" },
  RETAIL: { icon: User, color: "text-amber-400", label: "Retail" },
  ALGO: { icon: Cpu, color: "text-emerald-400", label: "Algo" },
  MARKET_MAKER: { icon: Scale, color: "text-moonlight", label: "MM" },
};

const SCENARIO_OPTIONS = [
  { value: "", label: "No scenario (free market)" },
  { value: "rbi_rate_cut", label: "RBI Rate Cut" },
  { value: "rbi_rate_hike", label: "RBI Rate Hike" },
  { value: "fii_outflow", label: "FII Outflow" },
  { value: "fii_inflow", label: "FII Inflow" },
  { value: "earnings_beat", label: "Earnings Beat" },
  { value: "earnings_miss", label: "Earnings Miss" },
  { value: "vix_spike", label: "VIX Spike" },
  { value: "global_selloff", label: "Global Selloff" },
  { value: "rupee_crash", label: "Rupee Crash" },
];

const INJECT_SCENARIO_OPTIONS = SCENARIO_OPTIONS.filter((s) => s.value !== "");

type SimTab = "agents" | "predictions" | "activity" | "report";

// ── Run List Item ──────────────────────────────────────────────

function SimRunListItem({
  run,
  isViewed,
  onView,
  onDelete,
}: {
  run: SimulationRun;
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
            {run.symbol} · {run.market_date}
          </p>
          <span
            className={`text-xs px-1.5 py-0.5 rounded border shrink-0 ${s.className}`}
          >
            {s.label}
          </span>
        </div>
        {run.scenario_text && (
          <p className="text-dim text-xs mt-1 truncate">
            {run.scenario_text.slice(0, 60)}
          </p>
        )}
        <div className="flex items-center gap-3 mt-1.5 text-xs text-moonlight">
          <span>{run.agent_count} agents</span>
          <span>{run.total_ticks} ticks</span>
          {run.consensus && (
            <span
              className={
                run.consensus.direction === "BULLISH"
                  ? "text-profit"
                  : run.consensus.direction === "BEARISH"
                    ? "text-loss"
                    : "text-moonlight"
              }
            >
              {run.consensus.direction}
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

// ── Agent Card ─────────────────────────────────────────────────

function AgentCard({ agent }: { agent: AgentState }) {
  const meta = PERSONA_META[agent.persona];
  const Icon = meta.icon;

  const positionColor =
    agent.position_side === "LONG"
      ? "text-profit"
      : agent.position_side === "SHORT"
        ? "text-loss"
        : "text-dim";

  const pnlColor = agent.pnl >= 0 ? "text-profit" : "text-loss";

  return (
    <div className="cosmic-card p-3 space-y-2">
      <div className="flex items-center gap-2">
        <Icon size={14} className={meta.color} />
        <span
          className={`text-xs font-semibold uppercase tracking-wide ${meta.color}`}
        >
          {meta.label}
        </span>
        <span className="text-star-white text-sm font-medium truncate flex-1 text-right">
          {agent.name}
        </span>
      </div>
      <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-xs">
        <span className="text-moonlight">Position</span>
        <span className={`font-medium text-right ${positionColor}`}>
          {agent.position_side}{" "}
          {agent.position_size > 0 && (
            <span className="text-moonlight font-normal">
              {agent.position_size}L
            </span>
          )}
        </span>
        <span className="text-moonlight">PnL</span>
        <span className={`font-mono text-right ${pnlColor}`}>
          {agent.pnl >= 0 ? "+" : ""}
          {"₹" + agent.pnl.toLocaleString("en-IN")}
        </span>
        <span className="text-moonlight">Confidence</span>
        <span className="text-star-white text-right">
          {(agent.confidence * 100).toFixed(0)}%
        </span>
        <span className="text-moonlight">Accuracy</span>
        <span className="text-nova-cyan text-right">
          {(agent.accuracy_score * 100).toFixed(0)}%
        </span>
      </div>
      {agent.last_reasoning && (
        <p className="text-dim text-xs italic border-t border-cosmic-border/50 pt-2 leading-snug line-clamp-2">
          "{agent.last_reasoning}"
        </p>
      )}
    </div>
  );
}

// ── Consensus Card ─────────────────────────────────────────────

function ConsensusCard({ runId, isLive }: { runId: string; isLive: boolean }) {
  const { data, isLoading } = useQuery({
    queryKey: ["sim-predictions", runId],
    queryFn: () =>
      api.get<SimulationPredictionsResponse>(
        `/simulation/${runId}/predictions`,
      ),
    refetchInterval: isLive ? 2000 : false,
  });

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-12 text-moonlight">
        <Loader2 className="animate-spin mr-2" size={16} /> Loading
        predictions...
      </div>
    );
  }

  if (!data) {
    return (
      <p className="text-center text-dim py-12 text-sm">
        No predictions yet — simulation still starting
      </p>
    );
  }

  const c = data.consensus;
  const directionColor =
    c.direction === "BULLISH"
      ? "text-profit"
      : c.direction === "BEARISH"
        ? "text-loss"
        : "text-moonlight";

  const DirectionIcon =
    c.direction === "BULLISH"
      ? ChevronUp
      : c.direction === "BEARISH"
        ? ChevronDown
        : Minus;

  const bullPct = Math.round(c.bull_pct * 100);
  const bearPct = Math.round(c.bear_pct * 100);
  const neutralPct = Math.round(c.neutral_pct * 100);

  return (
    <div className="space-y-4">
      {/* Direction banner */}
      <div className="cosmic-card p-4 flex items-center gap-4">
        <DirectionIcon size={36} className={directionColor} />
        <div className="flex-1">
          <div className="flex items-center gap-2">
            <span className={`text-xl font-bold ${directionColor}`}>
              {c.direction}
            </span>
            <span className="text-moonlight text-sm">
              {(c.confidence * 100).toFixed(0)}% confidence
            </span>
          </div>
          <p className="text-dim text-xs mt-1">
            Target:{" "}
            <span className="text-star-white font-mono">
              {"₹" + c.price_target.toLocaleString("en-IN")}
            </span>{" "}
            <span className="text-dim">
              ({"₹" + c.price_target_low.toLocaleString("en-IN")} —{" "}
              {"₹" + c.price_target_high.toLocaleString("en-IN")})
            </span>
          </p>
        </div>
      </div>

      {/* Bull / Bear / Neutral bar */}
      <div className="cosmic-card p-4 space-y-3">
        <p className="text-moonlight text-xs font-medium uppercase tracking-wide">
          Market Sentiment
        </p>
        <div className="flex h-3 rounded-full overflow-hidden gap-0.5">
          <div
            className="bg-profit transition-all"
            style={{ width: `${bullPct}%` }}
            title={`Bull ${bullPct}%`}
          />
          <div
            className="bg-moonlight/40 transition-all"
            style={{ width: `${neutralPct}%` }}
            title={`Neutral ${neutralPct}%`}
          />
          <div
            className="bg-loss transition-all"
            style={{ width: `${bearPct}%` }}
            title={`Bear ${bearPct}%`}
          />
        </div>
        <div className="flex justify-between text-xs">
          <span className="text-profit">Bull {bullPct}%</span>
          <span className="text-moonlight">Neutral {neutralPct}%</span>
          <span className="text-loss">Bear {bearPct}%</span>
        </div>
      </div>

      {/* Arguments */}
      <div className="grid grid-cols-1 gap-3">
        {c.strongest_bull_argument && (
          <div className="cosmic-card p-3 border-l-2 border-profit/50">
            <p className="text-xs text-profit font-medium mb-1">
              Strongest Bull Argument
            </p>
            <p className="text-sm text-star-white leading-snug">
              {c.strongest_bull_argument}
            </p>
          </div>
        )}
        {c.strongest_bear_argument && (
          <div className="cosmic-card p-3 border-l-2 border-loss/50">
            <p className="text-xs text-loss font-medium mb-1">
              Strongest Bear Argument
            </p>
            <p className="text-sm text-star-white leading-snug">
              {c.strongest_bear_argument}
            </p>
          </div>
        )}
        {c.minority_report && (
          <div className="cosmic-card p-3 border-l-2 border-nova-purple/50">
            <p className="text-xs text-nova-purple font-medium mb-1">
              Minority Report
            </p>
            <p className="text-sm text-moonlight leading-snug">
              {c.minority_report}
            </p>
          </div>
        )}
      </div>
    </div>
  );
}

// ── Activity Feed ──────────────────────────────────────────────

function ActivityFeed({ runId, isLive }: { runId: string; isLive: boolean }) {
  const { data, isLoading } = useQuery({
    queryKey: ["sim-predictions-activity", runId],
    queryFn: () =>
      api.get<SimulationPredictionsResponse>(
        `/simulation/${runId}/predictions`,
      ),
    refetchInterval: isLive ? 2000 : false,
  });

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-12 text-moonlight">
        <Loader2 className="animate-spin mr-2" size={16} /> Loading activity...
      </div>
    );
  }

  const trades: AgentTradeRecord[] =
    data?.agent_trades?.slice(-50).reverse() ?? [];

  if (trades.length === 0) {
    return (
      <p className="text-center text-dim py-12 text-sm">
        No trade activity yet
      </p>
    );
  }

  return (
    <div className="space-y-1.5 max-h-[60vh] overflow-y-auto pr-1">
      {trades.map((trade, idx) => {
        const meta = PERSONA_META[trade.persona];
        const actionColor =
          trade.action === "BUY"
            ? "text-profit"
            : trade.action === "SELL"
              ? "text-loss"
              : trade.action === "CLOSE"
                ? "text-amber-400"
                : "text-dim";

        return (
          <div
            key={`${trade.agent_id}-${trade.tick}-${idx}`}
            className="flex gap-2.5 px-3 py-2 rounded-lg bg-void/40 border border-cosmic-border/30 text-xs"
          >
            <span className="text-dim shrink-0 font-mono w-14">
              Tick {trade.tick}
            </span>
            <span className={`shrink-0 font-medium ${meta.color}`}>
              {trade.agent_name}
            </span>
            <span className={`shrink-0 font-semibold ${actionColor}`}>
              {trade.action}
            </span>
            {trade.action !== "HOLD" && (
              <span className="text-moonlight shrink-0">
                {trade.quantity}L @{" "}
                <span className="text-star-white font-mono">
                  {"₹" + trade.price.toLocaleString("en-IN")}
                </span>
              </span>
            )}
            <span className="text-dim shrink-0">
              conf: {(trade.confidence * 100).toFixed(0)}%
            </span>
            {trade.reasoning && (
              <span className="text-dim italic truncate">
                — "{trade.reasoning}"
              </span>
            )}
          </div>
        );
      })}
    </div>
  );
}

// ── Report Panel ───────────────────────────────────────────────

function ReportPanel({ runId }: { runId: string }) {
  const generateMutation = useMutation({
    mutationFn: () =>
      api.get<SimulationReportResponse>(
        `/simulation/${runId}/report?regenerate=true`,
      ),
  });

  const { data: existingReport } = useQuery({
    queryKey: ["sim-report", runId],
    queryFn: () =>
      api.get<SimulationReportResponse>(`/simulation/${runId}/report`),
    retry: false,
  });

  const report = generateMutation.data ?? existingReport;

  if (report) {
    return (
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <p className="text-xs text-moonlight">
            Generated by{" "}
            <span className="text-nova-cyan">{report.generated_by}</span>
          </p>
          <button
            onClick={() => generateMutation.mutate()}
            disabled={generateMutation.isPending}
            className="text-xs text-dim hover:text-moonlight transition-colors flex items-center gap-1"
          >
            {generateMutation.isPending ? (
              <Loader2 size={10} className="animate-spin" />
            ) : (
              <Zap size={10} />
            )}
            Regenerate
          </button>
        </div>
        <div className="cosmic-card p-4 prose prose-sm max-w-none">
          {report.report_markdown.split("\n\n").map((para, i) => {
            if (para.startsWith("# ")) {
              return (
                <h2
                  key={i}
                  className="text-star-white font-bold text-base mb-2 mt-4 first:mt-0"
                >
                  {para.replace(/^# /, "")}
                </h2>
              );
            }
            if (para.startsWith("## ")) {
              return (
                <h3
                  key={i}
                  className="text-nova-cyan font-semibold text-sm mb-1.5 mt-3"
                >
                  {para.replace(/^## /, "")}
                </h3>
              );
            }
            if (para.startsWith("- ") || para.startsWith("* ")) {
              const items = para.split("\n").filter((l) => l.match(/^[-*] /));
              return (
                <ul key={i} className="space-y-0.5 mb-2">
                  {items.map((item, j) => (
                    <li key={j} className="text-sm text-moonlight flex gap-2">
                      <span className="text-nova-cyan shrink-0 mt-0.5">•</span>
                      <span>{item.replace(/^[-*] /, "")}</span>
                    </li>
                  ))}
                </ul>
              );
            }
            if (para.startsWith("**") && para.endsWith("**")) {
              return (
                <p
                  key={i}
                  className="text-star-white font-semibold text-sm mb-2"
                >
                  {para.replace(/\*\*/g, "")}
                </p>
              );
            }
            return (
              <p
                key={i}
                className="text-sm text-moonlight leading-relaxed mb-2"
              >
                {para}
              </p>
            );
          })}
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-col items-center justify-center py-16 gap-4">
      <FileText size={40} className="text-nova-purple/30" />
      <p className="text-moonlight text-sm">No report generated yet</p>
      <button
        onClick={() => generateMutation.mutate()}
        disabled={generateMutation.isPending}
        className="flex items-center gap-2 px-4 py-2 rounded-lg bg-nova-purple/20 border border-nova-purple/40 text-nova-purple hover:bg-nova-purple/30 disabled:opacity-50 disabled:cursor-not-allowed transition-colors text-sm font-medium"
      >
        {generateMutation.isPending ? (
          <Loader2 size={14} className="animate-spin" />
        ) : (
          <Zap size={14} />
        )}
        Generate Report
      </button>
      {generateMutation.isError && (
        <p className="text-loss text-xs">
          Failed to generate report. Try again.
        </p>
      )}
    </div>
  );
}

// ── Scenario Injector ──────────────────────────────────────────

function ScenarioInjector({ runId }: { runId: string }) {
  const [scenario, setScenario] = useState("");
  const [customText, setCustomText] = useState("");
  const [severity, setSeverity] = useState(5);

  const injectMutation = useMutation({
    mutationFn: (payload: { scenario_text: string; severity: number }) =>
      api.post<void>(`/simulation/${runId}/inject`, payload),
    onSuccess: () => {
      setScenario("");
      setCustomText("");
      setSeverity(5);
    },
  });

  return (
    <div className="cosmic-card p-3 space-y-3 border-nova-purple/20">
      <p className="text-xs font-medium text-nova-purple uppercase tracking-wide flex items-center gap-1.5">
        <Zap size={11} /> Inject Scenario
      </p>
      <div className="grid grid-cols-2 gap-2">
        <select
          value={scenario}
          onChange={(e) => setScenario(e.target.value)}
          className="col-span-2 px-2 py-1.5 rounded bg-void/60 border border-cosmic-border text-star-white text-xs focus:outline-none focus:border-nova-purple/50"
        >
          <option value="">Select scenario...</option>
          {INJECT_SCENARIO_OPTIONS.map((opt) => (
            <option key={opt.value} value={opt.value}>
              {opt.label}
            </option>
          ))}
        </select>
        <input
          value={customText}
          onChange={(e) => setCustomText(e.target.value)}
          placeholder="Custom description..."
          className="col-span-2 px-2 py-1.5 rounded bg-void/60 border border-cosmic-border text-star-white text-xs placeholder:text-dim focus:outline-none focus:border-nova-purple/50"
        />
        <div className="col-span-2 flex items-center gap-2">
          <span className="text-dim text-xs shrink-0">Severity {severity}</span>
          <input
            type="range"
            min={1}
            max={10}
            value={severity}
            onChange={(e) => setSeverity(Number(e.target.value))}
            className="flex-1 accent-nova-purple"
          />
          <span className="text-dim text-xs shrink-0">10</span>
        </div>
      </div>
      <button
        onClick={() =>
          injectMutation.mutate({
            scenario_text: scenario || customText,
            severity: severity / 10,
          })
        }
        disabled={injectMutation.isPending || (!scenario && !customText.trim())}
        className="w-full flex items-center justify-center gap-1.5 px-3 py-1.5 rounded bg-nova-purple/20 border border-nova-purple/40 text-nova-purple hover:bg-nova-purple/30 disabled:opacity-40 disabled:cursor-not-allowed transition-colors text-xs font-medium"
      >
        {injectMutation.isPending ? (
          <Loader2 size={12} className="animate-spin" />
        ) : (
          <Zap size={12} />
        )}
        Inject
      </button>
      {injectMutation.isSuccess && (
        <p className="text-profit text-xs text-center">Scenario injected</p>
      )}
    </div>
  );
}

// ── Agents Panel ───────────────────────────────────────────────

function AgentsPanel({ runId, isLive }: { runId: string; isLive: boolean }) {
  const { data, isLoading } = useQuery({
    queryKey: ["sim-agents", runId],
    queryFn: () =>
      api.get<SimulationAgentsResponse>(`/simulation/${runId}/agents`),
    refetchInterval: isLive ? 2000 : false,
  });

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-12 text-moonlight">
        <Loader2 className="animate-spin mr-2" size={16} /> Loading agents...
      </div>
    );
  }

  const agents: AgentState[] = data?.agents ?? [];

  if (agents.length === 0) {
    return (
      <p className="text-center text-dim py-12 text-sm">No agent data yet</p>
    );
  }

  // Group by persona for summary
  const personaSummary = Object.entries(PERSONA_META)
    .map(([persona, meta]) => {
      const group = agents.filter(
        (a) => a.persona === (persona as AgentPersona),
      );
      const totalPnl = group.reduce((sum, a) => sum + a.pnl, 0);
      return {
        persona: persona as AgentPersona,
        meta,
        count: group.length,
        totalPnl,
      };
    })
    .filter((g) => g.count > 0);

  return (
    <div className="space-y-4">
      {/* Persona summary row */}
      <div className="flex gap-2 flex-wrap">
        {personaSummary.map(({ persona, meta, count, totalPnl }) => {
          const Icon = meta.icon;
          const pnlColor = totalPnl >= 0 ? "text-profit" : "text-loss";
          return (
            <div
              key={persona}
              className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-void/60 border border-cosmic-border text-xs"
            >
              <Icon size={12} className={meta.color} />
              <span className={meta.color}>{meta.label}</span>
              <span className="text-dim">×{count}</span>
              <span className={`font-mono ${pnlColor}`}>
                {totalPnl >= 0 ? "+" : ""}
                {"₹" + Math.round(totalPnl).toLocaleString("en-IN")}
              </span>
            </div>
          );
        })}
      </div>

      {/* Agent grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
        {agents.map((agent) => (
          <AgentCard key={agent.id} agent={agent} />
        ))}
      </div>
    </div>
  );
}

// ── Main Page ──────────────────────────────────────────────────

function SimulationPage() {
  const {
    activeRun,
    setActiveRun,
    viewedRunId,
    setViewedRunId,
    formDefaults,
    setFormDefaults,
  } = useSimulationStore();

  const [activeTab, setActiveTab] = useState<SimTab>("agents");

  // Fetch run list
  const { data: runList, refetch: refetchRuns } = useQuery({
    queryKey: ["simulation-runs"],
    queryFn: () => api.get<SimulationListResponse>("/simulation/runs"),
    refetchInterval: 5000,
  });

  // Fetch viewed run details
  const { data: viewedRun } = useQuery({
    queryKey: ["simulation-run", viewedRunId],
    queryFn: () => api.get<SimulationRun>(`/simulation/${viewedRunId}`),
    enabled: !!viewedRunId,
    refetchInterval: viewedRunId ? 2000 : false,
  });

  // Start simulation mutation
  const startMutation = useMutation({
    mutationFn: (data: {
      symbol: string;
      market_date: string;
      config: { agent_count: number; ticks_per_run: number };
      scenario_text: string;
    }) =>
      api.post<{ id: string; status: SimulationStatus }>(
        "/simulation/run",
        data,
      ),
    onSuccess: (result) => {
      setActiveRun({ id: result.id, status: "pending" });
      setViewedRunId(result.id);
      void refetchRuns();
    },
  });

  // Stop mutation
  const stopMutation = useMutation({
    mutationFn: (id: string) => api.post<void>(`/simulation/${id}/stop`, {}),
    onSuccess: () => void refetchRuns(),
  });

  // Delete mutation
  const deleteMutation = useMutation({
    mutationFn: (id: string) => api.delete<void>(`/simulation/${id}`),
    onSuccess: (_result, id) => {
      if (viewedRunId === id) setViewedRunId(null);
      if (activeRun?.id === id) setActiveRun(null);
      void refetchRuns();
    },
  });

  const handleSubmit = () => {
    const scenarioText =
      formDefaults.scenarioText ||
      SCENARIO_OPTIONS.find((s) => s.value === formDefaults.scenarioText)
        ?.label ||
      "";
    startMutation.mutate({
      symbol: formDefaults.symbol,
      market_date: formDefaults.marketDate,
      config: {
        agent_count: formDefaults.agentCount,
        ticks_per_run: formDefaults.ticksPerRun,
      },
      scenario_text: scenarioText,
    });
  };

  const isLive =
    viewedRun?.status === "running" || viewedRun?.status === "pending";

  const runs: SimulationRun[] = runList?.runs ?? [];

  const TABS: { key: SimTab; icon: React.ElementType; label: string }[] = [
    { key: "agents", icon: Users, label: "Agents" },
    { key: "predictions", icon: BarChart2, label: "Predictions" },
    { key: "activity", icon: Activity, label: "Activity" },
    { key: "report", icon: FileText, label: "Report" },
  ];

  return (
    <div className="flex h-full">
      {/* Left panel — Form + Run list */}
      <div className="w-96 shrink-0 border-r border-cosmic-border overflow-y-auto p-4 space-y-4">
        {/* Header */}
        <div className="flex items-center gap-2">
          <Radar size={20} className="text-nova-purple" />
          <h1 className="text-lg font-bold text-star-white">
            Market Simulation
          </h1>
        </div>

        {/* Config form */}
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="text-xs text-moonlight mb-1 block">Symbol</label>
            <input
              value={formDefaults.symbol}
              onChange={(e) =>
                setFormDefaults({ symbol: e.target.value.toUpperCase() })
              }
              className="w-full px-2 py-1.5 rounded bg-void/60 border border-cosmic-border text-star-white text-sm focus:outline-none focus:border-nova-purple/50"
            />
          </div>
          <div>
            <label className="text-xs text-moonlight mb-1 block">
              Market Date
            </label>
            <input
              type="date"
              value={formDefaults.marketDate}
              onChange={(e) => setFormDefaults({ marketDate: e.target.value })}
              className="w-full px-2 py-1.5 rounded bg-void/60 border border-cosmic-border text-star-white text-sm focus:outline-none focus:border-nova-purple/50"
            />
          </div>
          <div>
            <label className="text-xs text-moonlight mb-1 block">Agents</label>
            <input
              type="number"
              value={formDefaults.agentCount}
              onChange={(e) =>
                setFormDefaults({ agentCount: Number(e.target.value) })
              }
              min={5}
              max={200}
              step={5}
              className="w-full px-2 py-1.5 rounded bg-void/60 border border-cosmic-border text-star-white text-sm focus:outline-none focus:border-nova-purple/50"
            />
          </div>
          <div>
            <label className="text-xs text-moonlight mb-1 block">Ticks</label>
            <input
              type="number"
              value={formDefaults.ticksPerRun}
              onChange={(e) =>
                setFormDefaults({ ticksPerRun: Number(e.target.value) })
              }
              min={10}
              max={500}
              step={10}
              className="w-full px-2 py-1.5 rounded bg-void/60 border border-cosmic-border text-star-white text-sm focus:outline-none focus:border-nova-purple/50"
            />
          </div>
        </div>

        {/* Scenario */}
        <div className="space-y-2">
          <label className="text-xs text-moonlight block">Scenario</label>
          <select
            value={
              SCENARIO_OPTIONS.some(
                (s) => s.value === formDefaults.scenarioText,
              )
                ? formDefaults.scenarioText
                : "__custom"
            }
            onChange={(e) => {
              if (e.target.value === "__custom") return;
              setFormDefaults({ scenarioText: e.target.value });
            }}
            className="w-full px-2 py-1.5 rounded bg-void/60 border border-cosmic-border text-star-white text-sm focus:outline-none focus:border-nova-purple/50"
          >
            {SCENARIO_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
            <option value="__custom">Custom...</option>
          </select>
          <textarea
            value={formDefaults.scenarioText}
            onChange={(e) => setFormDefaults({ scenarioText: e.target.value })}
            placeholder="Describe the market scenario (optional)..."
            rows={3}
            className="w-full px-3 py-2 rounded-lg bg-void/60 border border-cosmic-border text-star-white text-sm font-mono placeholder:text-dim resize-none focus:outline-none focus:border-nova-purple/50 transition-colors"
          />
        </div>

        {/* Action buttons */}
        <div className="flex gap-2">
          <button
            onClick={handleSubmit}
            disabled={startMutation.isPending || !formDefaults.symbol.trim()}
            className="flex-1 flex items-center justify-center gap-2 px-4 py-2 rounded-lg bg-nova-purple/20 border border-nova-purple/40 text-nova-purple hover:bg-nova-purple/30 disabled:opacity-50 disabled:cursor-not-allowed transition-colors text-sm font-medium"
          >
            {startMutation.isPending ? (
              <Loader2 size={14} className="animate-spin" />
            ) : (
              <Play size={14} />
            )}
            Run Simulation
          </button>
          {viewedRunId && isLive && (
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

        {startMutation.isError && (
          <p className="text-loss text-xs text-center">
            Failed to start simulation. Check your connection and try again.
          </p>
        )}

        {/* Scenario injector for active runs */}
        {viewedRunId && isLive && <ScenarioInjector runId={viewedRunId} />}

        {/* Run list */}
        <div className="space-y-2">
          <h3 className="text-sm font-medium text-moonlight">Recent Runs</h3>
          {runs.length === 0 && (
            <p className="text-dim text-xs py-4 text-center">
              No simulation runs yet
            </p>
          )}
          {runs.map((run) => (
            <SimRunListItem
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
            <Radar size={48} className="text-nova-purple/30 mb-4" />
            <p className="text-lg font-medium">Market Simulation</p>
            <p className="text-sm text-dim mt-1 text-center max-w-sm">
              Run a multi-agent simulation to generate crowd-sourced market
              consensus and price predictions
            </p>
            <div className="mt-6 grid grid-cols-2 gap-3 text-xs text-center max-w-xs">
              {Object.entries(PERSONA_META).map(([persona, meta]) => {
                const Icon = meta.icon;
                return (
                  <div
                    key={persona}
                    className="flex items-center gap-2 px-3 py-2 rounded-lg bg-void/40 border border-cosmic-border"
                  >
                    <Icon size={14} className={meta.color} />
                    <span className={meta.color}>{meta.label}</span>
                  </div>
                );
              })}
            </div>
          </div>
        ) : (
          <div className="space-y-4">
            {/* Run header */}
            {viewedRun && (
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-star-white font-bold">
                    {viewedRun.symbol} · {viewedRun.market_date}
                  </h2>
                  <p className="text-dim text-xs mt-0.5">
                    {viewedRun.agent_count} agents · {viewedRun.total_ticks}{" "}
                    ticks
                    {viewedRun.scenario_text && (
                      <span className="text-nova-purple/80">
                        {" "}
                        · {viewedRun.scenario_text.slice(0, 40)}
                      </span>
                    )}
                  </p>
                </div>
                <span
                  className={`text-sm px-2 py-1 rounded border ${STATUS_STYLES[viewedRun.status].className}`}
                >
                  {STATUS_STYLES[viewedRun.status].label}
                  {isLive && (
                    <Loader2 size={12} className="inline ml-1 animate-spin" />
                  )}
                </span>
              </div>
            )}

            {/* Error display */}
            {viewedRun?.error && (
              <div className="px-3 py-2 rounded-lg bg-loss/10 border border-loss/30 text-loss text-sm">
                {viewedRun.error}
              </div>
            )}

            {/* Tabs */}
            <div className="flex gap-1 border-b border-cosmic-border">
              {TABS.map(({ key, icon: Icon, label }) => (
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
            <div>
              {activeTab === "agents" && viewedRunId && (
                <AgentsPanel runId={viewedRunId} isLive={isLive ?? false} />
              )}
              {activeTab === "predictions" && viewedRunId && (
                <ConsensusCard runId={viewedRunId} isLive={isLive ?? false} />
              )}
              {activeTab === "activity" && viewedRunId && (
                <ActivityFeed runId={viewedRunId} isLive={isLive ?? false} />
              )}
              {activeTab === "report" && viewedRunId && (
                <ReportPanel runId={viewedRunId} />
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
