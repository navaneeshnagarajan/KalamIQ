import { useQuery } from "@tanstack/react-query";
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import { api } from "@/lib/api-client";
import type {
  RiskSummaryResponse,
  GreekValues,
  PositionGreeks,
  ThetaDecayPoint,
} from "@/lib/types";

function GreekCard({
  label,
  value,
  unit,
  color,
}: {
  label: string;
  value: number;
  unit?: string;
  color: string;
}) {
  const isPositive = value >= 0;
  return (
    <div className="cosmic-card p-4">
      <p className="text-moonlight text-xs mb-1">{label}</p>
      <p className="text-2xl font-price font-bold" style={{ color }}>
        {isPositive ? "+" : ""}
        {value.toFixed(4)}
        {unit && (
          <span className="text-sm font-normal text-moonlight ml-1">
            {unit}
          </span>
        )}
      </p>
    </div>
  );
}

function GreeksSummary({ total }: { total: GreekValues }) {
  return (
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
      <GreekCard label="Net Delta" value={total.delta} color="#00e5ff" />
      <GreekCard label="Net Gamma" value={total.gamma} color="#b39ddb" />
      <GreekCard
        label="Net Theta"
        value={total.theta}
        unit="₹/day"
        color={total.theta < 0 ? "#ff5252" : "#00c853"}
      />
      <GreekCard label="Net Vega" value={total.vega} color="#f6c90e" />
    </div>
  );
}

function PositionTable({ positions }: { positions: PositionGreeks[] }) {
  return (
    <div className="cosmic-card p-4">
      <p className="text-moonlight text-xs mb-3">Position Breakdown</p>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-moonlight text-xs border-b border-cosmic-border">
              <th className="text-left py-2 pr-3">Symbol</th>
              <th className="text-right py-2 pr-3">Strike</th>
              <th className="text-right py-2 pr-3">Type</th>
              <th className="text-right py-2 pr-3">Qty</th>
              <th className="text-right py-2 pr-3">Delta</th>
              <th className="text-right py-2 pr-3">Gamma</th>
              <th className="text-right py-2 pr-3">Theta</th>
              <th className="text-right py-2 pr-3">Vega</th>
              <th className="text-right py-2">IV%</th>
            </tr>
          </thead>
          <tbody>
            {positions.length === 0 ? (
              <tr>
                <td
                  colSpan={9}
                  className="text-center text-moonlight py-6 text-xs"
                >
                  No open positions
                </td>
              </tr>
            ) : (
              positions.map((pos, i) => (
                <tr
                  key={i}
                  className="border-b border-cosmic-border/30 hover:bg-void/50"
                >
                  <td className="py-2 pr-3 text-star-white text-xs font-price">
                    {pos.symbol}
                  </td>
                  <td className="py-2 pr-3 text-right text-moonlight font-price">
                    {pos.strike.toLocaleString("en-IN")}
                  </td>
                  <td
                    className={`py-2 pr-3 text-right text-xs font-medium ${pos.option_type === "CE" ? "text-profit" : "text-loss"}`}
                  >
                    {pos.option_type}
                  </td>
                  <td
                    className={`py-2 pr-3 text-right font-price ${pos.quantity >= 0 ? "text-profit" : "text-loss"}`}
                  >
                    {pos.quantity}
                  </td>
                  <td className="py-2 pr-3 text-right text-moonlight font-price">
                    {pos.delta.toFixed(3)}
                  </td>
                  <td className="py-2 pr-3 text-right text-moonlight font-price">
                    {pos.gamma.toFixed(4)}
                  </td>
                  <td
                    className={`py-2 pr-3 text-right font-price ${pos.theta < 0 ? "text-loss" : "text-profit"}`}
                  >
                    {pos.theta.toFixed(2)}
                  </td>
                  <td className="py-2 pr-3 text-right text-moonlight font-price">
                    {pos.vega.toFixed(2)}
                  </td>
                  <td className="py-2 text-right text-moonlight font-price">
                    {(pos.iv * 100).toFixed(1)}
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

function VaRDisplay({ data }: { data: RiskSummaryResponse }) {
  const { var: varData } = data;
  return (
    <div className="cosmic-card p-4">
      <p className="text-moonlight text-xs mb-3">
        Value at Risk ({(varData.confidence * 100).toFixed(0)}% confidence)
      </p>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <p className="text-moonlight text-xs">1-Day VaR</p>
          <p className="text-loss text-xl font-price font-bold">
            -₹
            {varData.var_1day_inr.toLocaleString("en-IN", {
              maximumFractionDigits: 0,
            })}
          </p>
        </div>
        <div>
          <p className="text-moonlight text-xs">5-Day VaR</p>
          <p className="text-loss text-xl font-price font-bold">
            -₹
            {varData.var_5day_inr.toLocaleString("en-IN", {
              maximumFractionDigits: 0,
            })}
          </p>
        </div>
        <div>
          <p className="text-moonlight text-xs">Net Delta</p>
          <p className="text-star-white font-price">
            {varData.net_delta.toFixed(3)}
          </p>
        </div>
        <div>
          <p className="text-moonlight text-xs">Spot Move (1σ)</p>
          <p className="text-star-white font-price">
            ±{varData.spot_move_1sd.toFixed(0)}
          </p>
        </div>
      </div>
    </div>
  );
}

function ThetaChart({ data }: { data: ThetaDecayPoint[] }) {
  return (
    <div className="cosmic-card p-4">
      <p className="text-moonlight text-xs mb-3">
        Theta Decay (5-day projection)
      </p>
      <ResponsiveContainer width="100%" height={180}>
        <AreaChart
          data={data}
          margin={{ top: 5, right: 15, left: 15, bottom: 5 }}
        >
          <defs>
            <linearGradient id="thetaGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#b39ddb" stopOpacity={0.3} />
              <stop offset="95%" stopColor="#b39ddb" stopOpacity={0.05} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#2d3748" />
          <XAxis
            dataKey="date"
            tick={{ fill: "#a0aec0", fontSize: 10 }}
            stroke="#2d3748"
          />
          <YAxis
            tick={{ fill: "#a0aec0", fontSize: 10 }}
            tickFormatter={(v) => `₹${(v / 1000).toFixed(0)}K`}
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
              "Cumulative Theta",
            ]}
          />
          <Area
            type="monotone"
            dataKey="cumulative_theta"
            stroke="#b39ddb"
            strokeWidth={2}
            fill="url(#thetaGrad)"
            dot={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

export function PortfolioGreeks() {
  const { data, isLoading, error } = useQuery<RiskSummaryResponse>({
    queryKey: ["risk-summary"],
    queryFn: () => api.get<RiskSummaryResponse>("/analytics/risk-summary"),
    refetchInterval: 30_000,
    staleTime: 25_000,
  });

  if (isLoading) {
    return (
      <div className="space-y-4 animate-pulse">
        <div className="grid grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="cosmic-card p-4 h-20 bg-void/50" />
          ))}
        </div>
        <div className="cosmic-card p-4 h-40 bg-void/50" />
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="cosmic-card p-8 text-center">
        <p className="text-loss text-sm">
          Failed to load portfolio data. Check broker connection.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Header stats */}
      <div className="flex items-center justify-between text-xs text-moonlight">
        <span>
          {data.position_count} positions · Spot:{" "}
          <span className="font-price text-star-white">
            {data.spot.toLocaleString("en-IN")}
          </span>
        </span>
        <span
          className={`font-price font-bold ${data.unrealised_pnl_inr >= 0 ? "text-profit" : "text-loss"}`}
        >
          Unrealised: {data.unrealised_pnl_inr >= 0 ? "+" : ""}₹
          {data.unrealised_pnl_inr.toLocaleString("en-IN", {
            maximumFractionDigits: 0,
          })}
        </span>
      </div>

      {/* Greeks summary */}
      <GreeksSummary total={data.greeks.total} />

      {/* Position table */}
      <PositionTable positions={data.greeks.positions} />

      {/* VaR + Theta */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <VaRDisplay data={data} />
        {data.theta_projection.length > 0 && (
          <ThetaChart data={data.theta_projection} />
        )}
      </div>
    </div>
  );
}
