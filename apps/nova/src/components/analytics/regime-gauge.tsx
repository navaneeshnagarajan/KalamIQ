import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api-client";
import type { MarketRegime } from "@/lib/types";

interface GaugeProps {
  value: number;
  min: number;
  max: number;
  label: string;
  zones: Array<{ threshold: number; color: string; label: string }>;
}

function RadialGauge({ value, min, max, label, zones }: GaugeProps) {
  const pct = Math.max(0, Math.min((value - min) / (max - min), 1));
  // SVG arc parameters
  const R = 50;
  const cx = 60;
  const cy = 60;
  const startAngle = -210; // degrees
  const sweepRange = 240; // degrees
  const angleRad = ((startAngle + pct * sweepRange) * Math.PI) / 180;

  const needleX = cx + R * Math.cos(angleRad);
  const needleY = cy + R * Math.sin(angleRad);

  // Determine color from zones (highest threshold that value exceeds)
  let color = zones[0].color;
  let zoneLabel = zones[0].label;
  for (const zone of zones) {
    if (value >= zone.threshold) {
      color = zone.color;
      zoneLabel = zone.label;
    }
  }

  // Build arc segments
  const arcPath = (fromPct: number, toPct: number, clr: string) => {
    const a1 = ((startAngle + fromPct * sweepRange) * Math.PI) / 180;
    const a2 = ((startAngle + toPct * sweepRange) * Math.PI) / 180;
    const x1 = cx + R * Math.cos(a1);
    const y1 = cy + R * Math.sin(a1);
    const x2 = cx + R * Math.cos(a2);
    const y2 = cy + R * Math.sin(a2);
    const large = toPct - fromPct > 0.5 ? 1 : 0;
    return (
      <path
        key={clr + fromPct}
        d={`M ${x1} ${y1} A ${R} ${R} 0 ${large} 1 ${x2} ${y2}`}
        stroke={clr}
        strokeWidth={8}
        fill="none"
        strokeLinecap="round"
        opacity={0.5}
      />
    );
  };

  // Zone arc boundaries
  const zonePcts = zones.map((z) => (z.threshold - min) / (max - min));

  return (
    <div className="flex flex-col items-center">
      <svg width={120} height={90} viewBox="0 0 120 90">
        {/* Background track */}
        <path
          d="M 10 60 A 50 50 0 1 1 110 60"
          stroke="#2d3748"
          strokeWidth={8}
          fill="none"
          strokeLinecap="round"
        />
        {/* Zone arcs */}
        {zones.map((zone, i) => {
          const from = zonePcts[i] ?? 0;
          const to = zonePcts[i + 1] ?? 1;
          return arcPath(from, to, zone.color);
        })}
        {/* Needle */}
        <line
          x1={cx}
          y1={cy}
          x2={needleX}
          y2={needleY}
          stroke={color}
          strokeWidth={2.5}
          strokeLinecap="round"
        />
        <circle cx={cx} cy={cy} r={4} fill={color} />
        {/* Value text */}
        <text
          x={cx}
          y={cy + 18}
          textAnchor="middle"
          fill="#e2e8f0"
          fontSize={13}
          fontFamily="monospace"
          fontWeight="bold"
        >
          {value.toFixed(1)}
        </text>
      </svg>
      <p className="text-moonlight text-xs mt-0">{label}</p>
      <span className="text-xs font-medium mt-0.5" style={{ color }}>
        {zoneLabel}
      </span>
    </div>
  );
}

const REGIME_COLORS: Record<string, string> = {
  trending_up: "#00c853",
  trending_down: "#ff5252",
  rangebound: "#f6c90e",
  volatile: "#00e5ff",
};

export function RegimeGauge() {
  const { data, isLoading, error } = useQuery<MarketRegime>({
    queryKey: ["market-regime"],
    queryFn: () => api.get<MarketRegime>("/strategies/regime"),
    refetchInterval: 60_000,
    staleTime: 55_000,
  });

  if (isLoading) {
    return (
      <div className="cosmic-card p-8 flex justify-center animate-pulse">
        <div className="grid grid-cols-3 gap-8">
          {[1, 2, 3].map((i) => (
            <div key={i} className="w-32 h-28 bg-void/50 rounded" />
          ))}
        </div>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="cosmic-card p-8 text-center">
        <p className="text-loss text-sm">Failed to load regime data.</p>
      </div>
    );
  }

  const regimeColor = REGIME_COLORS[data.regime] ?? "#a0aec0";
  const regimeLabel = data.regime.replace("_", " ").toUpperCase();

  return (
    <div className="space-y-6 max-w-2xl mx-auto">
      <div className="cosmic-card p-6">
        <div className="grid grid-cols-3 gap-6 mb-6">
          <RadialGauge
            value={data.vix}
            min={0}
            max={50}
            label="VIX"
            zones={[
              { threshold: 0, color: "#00c853", label: "Low" },
              { threshold: 15, color: "#f6c90e", label: "Mid" },
              { threshold: 25, color: "#ff5252", label: "High" },
            ]}
          />
          <RadialGauge
            value={data.adx}
            min={0}
            max={60}
            label="ADX"
            zones={[
              { threshold: 0, color: "#4a5568", label: "Weak" },
              { threshold: 20, color: "#f6c90e", label: "Moderate" },
              { threshold: 40, color: "#00e5ff", label: "Strong" },
            ]}
          />
          <RadialGauge
            value={data.pcr}
            min={0}
            max={2}
            label="PCR"
            zones={[
              { threshold: 0, color: "#00c853", label: "Bullish" },
              { threshold: 0.7, color: "#e2e8f0", label: "Neutral" },
              { threshold: 1.3, color: "#ff5252", label: "Bearish" },
            ]}
          />
        </div>

        {/* Regime badge */}
        <div className="text-center border-t border-cosmic-border/30 pt-4">
          <p className="text-moonlight text-xs mb-2">Market Regime</p>
          <span
            className="text-2xl font-bold tracking-widest px-6 py-2 rounded-lg border inline-block"
            style={{
              color: regimeColor,
              borderColor: `${regimeColor}40`,
              background: `${regimeColor}10`,
            }}
          >
            {regimeLabel}
          </span>
          <p className="text-moonlight text-xs mt-2">
            Confidence: {(data.confidence * 100).toFixed(0)}%
          </p>
        </div>

        {/* Suggested strategies */}
        {data.suggested_strategies.length > 0 && (
          <div className="mt-4">
            <p className="text-moonlight text-xs mb-2 text-center">
              Suggested Strategies
            </p>
            <div className="flex flex-wrap gap-2 justify-center">
              {data.suggested_strategies.map((s) => (
                <span
                  key={s}
                  className="px-3 py-1 rounded border border-cosmic-border text-sm text-moonlight"
                >
                  {s}
                </span>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
