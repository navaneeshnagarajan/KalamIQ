import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api-client";
import { useAnalyticsStore } from "@/stores/analytics-store";
import type { ScreenerSnapshotResponse, OISpurtRow } from "@/lib/types";

function PCRGauge({ pcr }: { pcr: number }) {
  const color =
    pcr < 0.7 ? "text-profit" : pcr > 1.3 ? "text-loss" : "text-star-white";
  const label = pcr < 0.7 ? "Bullish" : pcr > 1.3 ? "Bearish" : "Neutral";
  const pct = Math.min((pcr / 2) * 100, 100);

  return (
    <div className="cosmic-card p-4">
      <p className="text-moonlight text-xs mb-2">Put-Call Ratio</p>
      <div className={`text-3xl font-price font-bold mb-1 ${color}`}>
        {pcr.toFixed(2)}
      </div>
      <div className="text-xs text-moonlight mb-2">{label}</div>
      <div className="h-2 bg-void rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full transition-all ${pcr < 0.7 ? "bg-profit" : pcr > 1.3 ? "bg-loss" : "bg-nova-cyan"}`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

function IVRankBar({
  ivRank,
  currentIv,
}: {
  ivRank: number;
  currentIv: number;
}) {
  const color =
    ivRank < 30 ? "bg-profit" : ivRank > 70 ? "bg-loss" : "bg-yellow-400";
  const textColor =
    ivRank < 30 ? "text-profit" : ivRank > 70 ? "text-loss" : "text-yellow-400";

  return (
    <div className="cosmic-card p-4">
      <p className="text-moonlight text-xs mb-2">IV Rank</p>
      <div className={`text-3xl font-price font-bold mb-1 ${textColor}`}>
        {ivRank.toFixed(0)}
        <span className="text-base font-normal text-moonlight ml-1">%ile</span>
      </div>
      <div className="text-xs text-moonlight mb-2">
        Current IV: {(currentIv * 100).toFixed(1)}%
      </div>
      <div className="h-2 bg-void rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full transition-all ${color}`}
          style={{ width: `${Math.min(ivRank, 100)}%` }}
        />
      </div>
    </div>
  );
}

function MaxPainCard({
  maxPain,
  underlying,
}: {
  maxPain: number;
  underlying: string;
}) {
  return (
    <div className="cosmic-card p-4">
      <p className="text-moonlight text-xs mb-2">Max Pain Strike</p>
      <div className="text-3xl font-price font-bold text-nova-cyan">
        {maxPain.toLocaleString("en-IN")}
      </div>
      <div className="text-xs text-moonlight mt-1">{underlying}</div>
    </div>
  );
}

function OISpurtsTable({ rows }: { rows: OISpurtRow[] }) {
  return (
    <div className="cosmic-card p-4">
      <p className="text-moonlight text-xs mb-3">OI Spurts (Top Strikes)</p>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-moonlight text-xs border-b border-cosmic-border">
              <th className="text-left py-2 pr-4">Strike</th>
              <th className="text-right py-2 pr-4">CE OI</th>
              <th className="text-right py-2 pr-4">PE OI</th>
              <th className="text-right py-2 pr-4">Total OI</th>
              <th className="text-right py-2">% of Max</th>
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 ? (
              <tr>
                <td
                  colSpan={5}
                  className="text-center text-moonlight py-6 text-xs"
                >
                  No data available
                </td>
              </tr>
            ) : (
              rows.map((row) => (
                <tr
                  key={row.strike}
                  className="border-b border-cosmic-border/30 hover:bg-void/50"
                >
                  <td className="py-2 pr-4 font-price text-star-white">
                    {row.strike.toLocaleString("en-IN")}
                  </td>
                  <td className="py-2 pr-4 text-right text-moonlight">
                    {(row.ce_oi / 1e5).toFixed(1)}L
                  </td>
                  <td className="py-2 pr-4 text-right text-moonlight">
                    {(row.pe_oi / 1e5).toFixed(1)}L
                  </td>
                  <td className="py-2 pr-4 text-right font-price text-star-white">
                    {(row.total_oi / 1e5).toFixed(1)}L
                  </td>
                  <td className="py-2 text-right">
                    <div className="flex items-center justify-end gap-2">
                      <div className="w-16 h-1.5 bg-void rounded-full overflow-hidden">
                        <div
                          className="h-full bg-nova-cyan rounded-full"
                          style={{
                            width: `${Math.min(row.oi_pct_of_max, 100)}%`,
                          }}
                        />
                      </div>
                      <span className="text-xs text-moonlight w-8 text-right">
                        {row.oi_pct_of_max.toFixed(0)}%
                      </span>
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function RegimeBadge({
  regime,
}: {
  regime: ScreenerSnapshotResponse["regime"];
}) {
  if (!regime) return null;

  const colorMap: Record<string, string> = {
    trending_up: "text-profit border-profit/40 bg-profit/10",
    trending_down: "text-loss border-loss/40 bg-loss/10",
    rangebound: "text-yellow-400 border-yellow-400/40 bg-yellow-400/10",
    volatile: "text-nova-cyan border-nova-cyan/40 bg-nova-cyan/10",
  };

  return (
    <div className="cosmic-card p-4">
      <p className="text-moonlight text-xs mb-2">Market Regime</p>
      <span
        className={`inline-block px-3 py-1 rounded border text-sm font-bold uppercase tracking-wider ${colorMap[regime.regime] ?? "text-moonlight"}`}
      >
        {regime.regime.replace("_", " ")}
      </span>
      {regime.suggested_strategies.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-1">
          {regime.suggested_strategies.slice(0, 3).map((s) => (
            <span
              key={s}
              className="text-xs bg-void border border-cosmic-border rounded px-2 py-0.5 text-moonlight"
            >
              {s}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

export function ScreenerGrid() {
  const underlying = useAnalyticsStore((s) => s.underlying);

  const { data, isLoading, error, dataUpdatedAt } =
    useQuery<ScreenerSnapshotResponse>({
      queryKey: ["screener-snapshot", underlying],
      queryFn: () =>
        api.get<ScreenerSnapshotResponse>(
          `/analytics/screener?underlying=${underlying}`,
        ),
      refetchInterval: 30_000,
      staleTime: 25_000,
    });

  if (isLoading) {
    return (
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 animate-pulse">
        {Array.from({ length: 4 }).map((_, i) => (
          <div key={i} className="cosmic-card p-4 h-24 bg-void/50" />
        ))}
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="cosmic-card p-8 text-center">
        <p className="text-loss text-sm">
          Failed to load screener data. Check broker connection.
        </p>
      </div>
    );
  }

  const lastUpdated = new Date(dataUpdatedAt).toLocaleTimeString("en-IN");

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <p className="text-moonlight text-xs">Auto-refreshes every 30s</p>
        <p className="text-moonlight text-xs">Last updated: {lastUpdated}</p>
      </div>

      {/* Top stat cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <PCRGauge pcr={data.pcr.pcr} />
        <IVRankBar
          ivRank={data.iv_rank.iv_rank}
          currentIv={data.iv_rank.current_iv}
        />
        <MaxPainCard
          maxPain={data.max_pain.max_pain_strike}
          underlying={data.max_pain.underlying}
        />
        <RegimeBadge regime={data.regime} />
      </div>

      {/* OI Spurts table */}
      <OISpurtsTable rows={data.oi_spurts.rows} />
    </div>
  );
}
