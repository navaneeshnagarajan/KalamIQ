/**
 * Straddle view — shows CE + PE premiums together for quick straddle analysis.
 * Displays combined premium, max pain, and breakeven levels.
 */

import { useOptionChain } from "../hooks/useOptionChain";
import { useTradingStore } from "../store/tradingStore";
import { formatINRDecimal, formatPrice } from "../utils/formatting";

export function StraddleView() {
  const { chainData } = useOptionChain();
  const strike = useTradingStore((s) => s.strike);
  const spotPrice = useTradingStore((s) => s.spotPrice);

  if (!chainData || chainData.strikes.length === 0) {
    return (
      <div className="flex items-center justify-center h-full text-text-muted text-sm">
        No data
      </div>
    );
  }

  // Get strikes around ATM for straddle display
  const atmIdx = chainData.strikes.findIndex((s) => s.strike === chainData.atmStrike);
  const displayRange = 5;
  const startIdx = Math.max(0, atmIdx - displayRange);
  const endIdx = Math.min(chainData.strikes.length, atmIdx + displayRange + 1);
  const visibleStrikes = chainData.strikes.slice(startIdx, endIdx);

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="flex items-center gap-4 px-3 py-1.5 bg-surface-2 border-b border-surface-3 text-xs">
        <span className="text-text-secondary font-semibold">Straddle View</span>
        <span className="text-text-secondary">
          Spot: <span className="text-text-primary font-mono">{formatINRDecimal(spotPrice)}</span>
        </span>
      </div>

      {/* Straddle table */}
      <div className="flex-1 overflow-auto scrollbar-thin">
        <table className="w-full text-xs font-mono">
          <thead className="sticky top-0 bg-surface-1 z-10">
            <tr className="text-text-muted">
              <th className="px-3 py-1.5 text-center font-medium">Strike</th>
              <th className="px-2 py-1.5 text-right font-medium text-accent-green">CE</th>
              <th className="px-2 py-1.5 text-right font-medium text-accent-red">PE</th>
              <th className="px-2 py-1.5 text-right font-medium text-accent-blue">Combined</th>
              <th className="px-2 py-1.5 text-right font-medium">Upper BE</th>
              <th className="px-2 py-1.5 text-right font-medium">Lower BE</th>
              <th className="px-2 py-1.5 text-right font-medium">CE IV</th>
              <th className="px-2 py-1.5 text-right font-medium">PE IV</th>
              <th className="px-2 py-1.5 text-right font-medium">IV Skew</th>
            </tr>
          </thead>
          <tbody>
            {visibleStrikes.map((s) => {
              const combined = s.ceLtp + s.peLtp;
              const upperBE = s.strike + combined;
              const lowerBE = s.strike - combined;
              const ivSkew = s.ceIv > 0 && s.peIv > 0 ? ((s.peIv - s.ceIv) * 100).toFixed(1) : "-";
              const isSelected = s.strike === strike;
              const isAtm = s.strike === chainData.atmStrike;

              return (
                <tr
                  key={s.strike}
                  onClick={() => useTradingStore.getState().setStrike(s.strike)}
                  className={`cursor-pointer transition-colors hover:bg-surface-2/50 ${
                    isSelected ? "bg-accent-blue/10" : ""
                  } ${isAtm ? "bg-surface-2" : ""}`}
                >
                  <td className={`px-3 py-1.5 text-center font-semibold ${isAtm ? "text-accent-blue" : "text-text-primary"}`}>
                    {s.strike}
                  </td>
                  <td className="px-2 py-1.5 text-right text-accent-green">
                    {s.ceLtp > 0 ? formatPrice(s.ceLtp) : "-"}
                  </td>
                  <td className="px-2 py-1.5 text-right text-accent-red">
                    {s.peLtp > 0 ? formatPrice(s.peLtp) : "-"}
                  </td>
                  <td className="px-2 py-1.5 text-right text-accent-blue font-semibold">
                    {combined > 0 ? formatPrice(combined) : "-"}
                  </td>
                  <td className="px-2 py-1.5 text-right text-text-secondary">
                    {combined > 0 ? formatPrice(upperBE) : "-"}
                  </td>
                  <td className="px-2 py-1.5 text-right text-text-secondary">
                    {combined > 0 ? formatPrice(lowerBE) : "-"}
                  </td>
                  <td className="px-2 py-1.5 text-right text-text-secondary">
                    {s.ceIv > 0 ? (s.ceIv * 100).toFixed(1) + "%" : "-"}
                  </td>
                  <td className="px-2 py-1.5 text-right text-text-secondary">
                    {s.peIv > 0 ? (s.peIv * 100).toFixed(1) + "%" : "-"}
                  </td>
                  <td className={`px-2 py-1.5 text-right ${
                    typeof ivSkew === "string" && ivSkew !== "-"
                      ? Number(ivSkew) > 0
                        ? "text-accent-green"
                        : "text-accent-red"
                      : "text-text-muted"
                  }`}>
                    {ivSkew}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
