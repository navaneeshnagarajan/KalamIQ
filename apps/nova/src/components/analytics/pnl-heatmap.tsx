import type { ScenarioPoint } from "@/lib/types";

interface PnLHeatmapProps {
  scenarios: ScenarioPoint[];
}

function cellColor(pnl: number, minPnl: number, maxPnl: number): string {
  if (pnl === 0) return "bg-void";
  if (pnl > 0) {
    const intensity = Math.min(pnl / (maxPnl || 1), 1);
    const alpha = Math.round(intensity * 180 + 30);
    return `rgba(0, 200, 83, ${alpha / 255})`;
  }
  const intensity = Math.min(Math.abs(pnl) / (Math.abs(minPnl) || 1), 1);
  const alpha = Math.round(intensity * 180 + 30);
  return `rgba(255, 82, 82, ${alpha / 255})`;
}

function formatPnL(pnl: number): string {
  const abs = Math.abs(pnl);
  const sign = pnl >= 0 ? "+" : "-";
  if (abs >= 1e5) return `${sign}${(abs / 1e5).toFixed(1)}L`;
  if (abs >= 1e3) return `${sign}${(abs / 1e3).toFixed(0)}K`;
  return `${sign}${abs.toFixed(0)}`;
}

export function PnLHeatmap({ scenarios }: PnLHeatmapProps) {
  if (!scenarios || scenarios.length === 0) {
    return (
      <div className="cosmic-card p-4">
        <p className="text-moonlight text-xs mb-2">Scenario P&amp;L Matrix</p>
        <div className="h-40 flex items-center justify-center">
          <p className="text-moonlight text-sm">No scenario data</p>
        </div>
      </div>
    );
  }

  // Get unique spot moves and IV changes from scenarios
  const spotMoves = [...new Set(scenarios.map((s) => s.spot_move_pct))].sort(
    (a, b) => a - b,
  );
  const ivChanges = [...new Set(scenarios.map((s) => s.iv_change))].sort(
    (a, b) => a - b,
  );

  const pnlValues = scenarios.map((s) => s.pnl);
  const minPnl = Math.min(...pnlValues);
  const maxPnl = Math.max(...pnlValues);

  const lookup = new Map(
    scenarios.map((s) => [`${s.spot_move_pct}_${s.iv_change}`, s]),
  );

  return (
    <div className="cosmic-card p-4">
      <p className="text-moonlight text-xs mb-3">
        Scenario P&amp;L Matrix (Spot Move % × IV Change %)
      </p>
      <div className="overflow-x-auto">
        <table className="text-xs">
          <thead>
            <tr>
              <th className="text-moonlight pr-2 pb-2 text-left whitespace-nowrap">
                Spot \ IV
              </th>
              {ivChanges.map((iv) => (
                <th
                  key={iv}
                  className="text-moonlight px-2 pb-2 text-center whitespace-nowrap min-w-[64px]"
                >
                  {iv > 0 ? "+" : ""}
                  {iv}%
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {spotMoves.map((spotMove) => (
              <tr key={spotMove}>
                <td className="text-moonlight pr-2 py-1 text-right whitespace-nowrap font-price">
                  {spotMove > 0 ? "+" : ""}
                  {spotMove}%
                </td>
                {ivChanges.map((iv) => {
                  const cell = lookup.get(`${spotMove}_${iv}`);
                  const pnl = cell?.pnl ?? 0;
                  const bgColor = cellColor(pnl, minPnl, maxPnl);
                  const textColor = pnl >= 0 ? "#00c853" : "#ff5252";

                  return (
                    <td
                      key={iv}
                      title={
                        cell
                          ? `Spot: ${cell.new_spot.toFixed(0)} | P&L: ₹${pnl.toLocaleString("en-IN")}`
                          : "No data"
                      }
                      className="px-2 py-1 text-center rounded cursor-default"
                      style={{
                        backgroundColor: bgColor,
                        color: textColor,
                        fontFamily: "monospace",
                        fontWeight: 600,
                      }}
                    >
                      {formatPnL(pnl)}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="flex items-center gap-4 mt-3 pt-3 border-t border-cosmic-border/30">
        <div className="flex items-center gap-1">
          <div className="w-3 h-3 rounded bg-profit/60" />
          <span className="text-moonlight text-xs">Profit</span>
        </div>
        <div className="flex items-center gap-1">
          <div className="w-3 h-3 rounded bg-loss/60" />
          <span className="text-moonlight text-xs">Loss</span>
        </div>
        <span className="text-moonlight text-xs ml-auto">
          Hover for details
        </span>
      </div>
    </div>
  );
}
