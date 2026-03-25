import { useCallback, useEffect } from "react";
import { useMutation } from "@tanstack/react-query";
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ReferenceLine,
  ResponsiveContainer,
} from "recharts";
import { Plus, Trash2 } from "lucide-react";
import { api } from "@/lib/api-client";
import { useAnalyticsStore } from "@/stores/analytics-store";
import type { PayoffLeg, PayoffRequest, PayoffResponse } from "@/lib/types";

const LOT_SIZES: Record<string, number> = {
  NIFTY: 75,
  BANKNIFTY: 30,
  FINNIFTY: 65,
  MIDCPNIFTY: 120,
};

const TEMPLATES: Array<{ label: string; legs: Omit<PayoffLeg, "strike">[] }> = [
  {
    label: "Straddle",
    legs: [
      { type: "CE", action: "SELL", premium: 100, lots: 1 },
      { type: "PE", action: "SELL", premium: 100, lots: 1 },
    ],
  },
  {
    label: "Strangle",
    legs: [
      { type: "CE", action: "SELL", premium: 50, lots: 1 },
      { type: "PE", action: "SELL", premium: 50, lots: 1 },
    ],
  },
  {
    label: "Bull Call",
    legs: [
      { type: "CE", action: "BUY", premium: 150, lots: 1 },
      { type: "CE", action: "SELL", premium: 80, lots: 1 },
    ],
  },
  {
    label: "Iron Condor",
    legs: [
      { type: "PE", action: "BUY", premium: 30, lots: 1 },
      { type: "PE", action: "SELL", premium: 70, lots: 1 },
      { type: "CE", action: "SELL", premium: 70, lots: 1 },
      { type: "CE", action: "BUY", premium: 30, lots: 1 },
    ],
  },
];

function LegRow({
  leg,
  index,
  onUpdate,
  onRemove,
}: {
  leg: PayoffLeg;
  index: number;
  onUpdate: (index: number, patch: Partial<PayoffLeg>) => void;
  onRemove: (index: number) => void;
}) {
  return (
    <div className="flex items-center gap-2 p-2 rounded bg-void/60 border border-cosmic-border/40">
      <span className="text-moonlight text-xs w-5 text-center">
        {index + 1}
      </span>

      <input
        type="number"
        value={leg.strike}
        onChange={(e) => onUpdate(index, { strike: Number(e.target.value) })}
        className="w-20 bg-void border border-cosmic-border rounded px-2 py-1 text-sm text-star-white font-price"
        placeholder="Strike"
      />

      <select
        value={leg.type}
        onChange={(e) =>
          onUpdate(index, { type: e.target.value as "CE" | "PE" })
        }
        className="bg-void border border-cosmic-border rounded px-2 py-1 text-sm text-star-white"
      >
        <option value="CE">CE</option>
        <option value="PE">PE</option>
      </select>

      <select
        value={leg.action}
        onChange={(e) =>
          onUpdate(index, { action: e.target.value as "BUY" | "SELL" })
        }
        className={`bg-void border border-cosmic-border rounded px-2 py-1 text-sm font-medium ${leg.action === "BUY" ? "text-profit" : "text-loss"}`}
      >
        <option value="BUY">BUY</option>
        <option value="SELL">SELL</option>
      </select>

      <div className="flex items-center gap-1">
        <span className="text-moonlight text-xs">₹</span>
        <input
          type="number"
          value={leg.premium}
          onChange={(e) => onUpdate(index, { premium: Number(e.target.value) })}
          className="w-20 bg-void border border-cosmic-border rounded px-2 py-1 text-sm text-star-white font-price"
          placeholder="Premium"
        />
      </div>

      <div className="flex items-center gap-1">
        <span className="text-moonlight text-xs">Lots</span>
        <input
          type="number"
          value={leg.lots}
          min={1}
          onChange={(e) => onUpdate(index, { lots: Number(e.target.value) })}
          className="w-14 bg-void border border-cosmic-border rounded px-2 py-1 text-sm text-star-white"
        />
      </div>

      <button
        onClick={() => onRemove(index)}
        className="ml-auto text-loss/60 hover:text-loss transition-colors"
      >
        <Trash2 size={14} />
      </button>
    </div>
  );
}

interface ChartPoint {
  spot: number;
  payoff: number;
}

function PayoffChart({
  data,
  breakevenPoints,
  spot,
}: {
  data: ChartPoint[];
  breakevenPoints: number[];
  spot?: number;
}) {
  const maxPayoff = Math.max(...data.map((d) => d.payoff));
  const minPayoff = Math.min(...data.map((d) => d.payoff));
  const domain = [
    Math.min(minPayoff * 1.1, minPayoff - 1000),
    Math.max(maxPayoff * 1.1, maxPayoff + 1000),
  ];

  return (
    <ResponsiveContainer width="100%" height={320}>
      <AreaChart
        data={data}
        margin={{ top: 10, right: 20, left: 20, bottom: 10 }}
      >
        <defs>
          <linearGradient id="profitGradient" x1="0" y1="0" x2="0" y2="1">
            <stop offset="5%" stopColor="#00c853" stopOpacity={0.3} />
            <stop offset="95%" stopColor="#00c853" stopOpacity={0.05} />
          </linearGradient>
          <linearGradient id="lossGradient" x1="0" y1="0" x2="0" y2="1">
            <stop offset="5%" stopColor="#ff5252" stopOpacity={0.05} />
            <stop offset="95%" stopColor="#ff5252" stopOpacity={0.3} />
          </linearGradient>
        </defs>
        <CartesianGrid strokeDasharray="3 3" stroke="#2d3748" />
        <XAxis
          dataKey="spot"
          tick={{ fill: "#a0aec0", fontSize: 11 }}
          tickFormatter={(v) => v.toLocaleString("en-IN")}
          stroke="#2d3748"
        />
        <YAxis
          domain={domain}
          tick={{ fill: "#a0aec0", fontSize: 11 }}
          tickFormatter={(v) =>
            v >= 0 ? `+${(v / 1000).toFixed(0)}K` : `${(v / 1000).toFixed(0)}K`
          }
          stroke="#2d3748"
        />
        <Tooltip
          contentStyle={{
            background: "#080c18",
            border: "1px solid #2d3748",
            borderRadius: 6,
            color: "#e2e8f0",
          }}
          formatter={(v) => [
            `₹${Number(v).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`,
            "P&L",
          ]}
          labelFormatter={(v) => `Spot: ${Number(v).toLocaleString("en-IN")}`}
        />
        <ReferenceLine y={0} stroke="#4a5568" strokeDasharray="4 4" />
        {breakevenPoints.map((be) => (
          <ReferenceLine
            key={be}
            x={be}
            stroke="#f6ad55"
            strokeDasharray="4 4"
            label={{
              value: `BE: ${be.toFixed(0)}`,
              fill: "#f6ad55",
              fontSize: 10,
            }}
          />
        ))}
        {spot && (
          <ReferenceLine
            x={spot}
            stroke="#f6ad55"
            strokeWidth={2}
            label={{
              value: "Spot",
              fill: "#f6ad55",
              fontSize: 10,
            }}
          />
        )}
        <Area
          type="monotone"
          dataKey="payoff"
          stroke="#00e5ff"
          strokeWidth={2}
          fill="url(#profitGradient)"
          dot={false}
          activeDot={{ r: 4, fill: "#00e5ff" }}
        />
      </AreaChart>
    </ResponsiveContainer>
  );
}

export function PayoffDiagram() {
  const underlying = useAnalyticsStore((s) => s.underlying);
  const {
    payoffLegs,
    payoffResult,
    addPayoffLeg,
    removePayoffLeg,
    updatePayoffLeg,
    clearPayoffLegs,
    setPayoffResult,
  } = useAnalyticsStore();
  const lotSize = LOT_SIZES[underlying] ?? 75;

  const mutation = useMutation({
    mutationFn: (req: PayoffRequest) =>
      api.post<PayoffResponse>("/analytics/payoff", req),
    onSuccess: (data) => setPayoffResult(data),
  });

  // Debounced recompute on leg change
  const recompute = useCallback(() => {
    if (payoffLegs.length === 0) {
      setPayoffResult(null);
      return;
    }
    const req: PayoffRequest = { legs: payoffLegs, lot_size: lotSize };
    mutation.mutate(req);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [payoffLegs, lotSize]);

  // Debounce 300ms
  useEffect(() => {
    const t = setTimeout(recompute, 300);
    return () => clearTimeout(t);
  }, [recompute]);

  const applyTemplate = (
    template: (typeof TEMPLATES)[number],
    baseStrike: number,
  ) => {
    clearPayoffLegs();
    template.legs.forEach((leg, i) => {
      const strikeOffset = i === 0 ? 0 : i % 2 === 0 ? 200 : 200;
      addPayoffLeg({ ...leg, strike: baseStrike + (i > 1 ? strikeOffset : 0) });
    });
  };

  const chartData: ChartPoint[] = payoffResult
    ? payoffResult.spots.map((s, i) => ({
        spot: s,
        payoff: payoffResult.payoffs[i],
      }))
    : [];

  return (
    <div className="space-y-4">
      {/* Templates */}
      <div className="flex flex-wrap gap-2">
        <span className="text-moonlight text-xs self-center">Quick:</span>
        {TEMPLATES.map((t) => (
          <button
            key={t.label}
            onClick={() => applyTemplate(t, 24000)}
            className="px-3 py-1 text-xs rounded border border-cosmic-border text-moonlight hover:border-nova-cyan/60 hover:text-nova-cyan transition-colors"
          >
            {t.label}
          </button>
        ))}
        <div className="ml-auto flex items-center gap-2">
          <span className="text-moonlight text-xs">Lot Size:</span>
          <span className="text-nova-cyan text-sm font-price">{lotSize}</span>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Leg editor */}
        <div className="cosmic-card p-4 space-y-3">
          <div className="flex items-center justify-between mb-2">
            <p className="text-moonlight text-sm">Legs</p>
            <button
              onClick={() =>
                addPayoffLeg({
                  strike: 24000,
                  type: "CE",
                  action: "BUY",
                  premium: 100,
                  lots: 1,
                })
              }
              className="flex items-center gap-1 text-nova-cyan text-xs hover:text-nova-cyan/80 transition-colors"
            >
              <Plus size={14} />
              Add Leg
            </button>
          </div>
          {payoffLegs.length === 0 ? (
            <p className="text-moonlight text-xs text-center py-4">
              No legs. Add a leg or pick a template.
            </p>
          ) : (
            <div className="space-y-2">
              {payoffLegs.map((leg, i) => (
                <LegRow
                  key={i}
                  leg={leg}
                  index={i}
                  onUpdate={updatePayoffLeg}
                  onRemove={removePayoffLeg}
                />
              ))}
            </div>
          )}
        </div>

        {/* Chart */}
        <div className="cosmic-card p-4 lg:col-span-2">
          {chartData.length > 0 ? (
            <>
              <PayoffChart
                data={chartData}
                breakevenPoints={payoffResult?.breakeven_points ?? []}
              />
              {/* Stats bar */}
              {payoffResult && (
                <div className="flex flex-wrap gap-4 mt-3 pt-3 border-t border-cosmic-border/30">
                  <div>
                    <p className="text-moonlight text-xs">Max Profit</p>
                    <p
                      className={`font-price text-sm font-bold ${payoffResult.max_profit === Infinity ? "text-nova-cyan" : "text-profit"}`}
                    >
                      {payoffResult.max_profit === Infinity
                        ? "Unlimited"
                        : `₹${payoffResult.max_profit.toLocaleString("en-IN", { maximumFractionDigits: 0 })}`}
                    </p>
                    {payoffResult.max_profit_note && (
                      <p className="text-moonlight text-xs">
                        {payoffResult.max_profit_note}
                      </p>
                    )}
                  </div>
                  <div>
                    <p className="text-moonlight text-xs">Max Loss</p>
                    <p
                      className={`font-price text-sm font-bold ${payoffResult.max_loss === -Infinity ? "text-nova-cyan" : "text-loss"}`}
                    >
                      {payoffResult.max_loss === -Infinity
                        ? "Unlimited"
                        : `₹${Math.abs(payoffResult.max_loss).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`}
                    </p>
                  </div>
                  <div>
                    <p className="text-moonlight text-xs">Breakeven(s)</p>
                    <p className="font-price text-sm text-star-white">
                      {payoffResult.breakeven_points.length > 0
                        ? payoffResult.breakeven_points
                            .map((be) => be.toFixed(0))
                            .join(", ")
                        : "—"}
                    </p>
                  </div>
                </div>
              )}
            </>
          ) : (
            <div className="h-80 flex items-center justify-center">
              <p className="text-moonlight text-sm">
                Add legs to see the payoff diagram
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
