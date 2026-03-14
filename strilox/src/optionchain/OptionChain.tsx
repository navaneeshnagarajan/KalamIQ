/**
 * Full option chain table with Greeks, OI, volume, and IV.
 * CE data on the left, strike in center, PE data on the right.
 */

import { useOptionChain } from "../hooks/useOptionChain";
import { useTradingStore } from "../store/tradingStore";
import { OIHighlighter } from "./OIHighlighter";
import { formatINRDecimal, formatCompact } from "../utils/formatting";

export function OptionChain() {
  const { chainData, loading, error } = useOptionChain();
  const strike = useTradingStore((s) => s.strike);
  const setStrike = useTradingStore((s) => s.setStrike);

  if (loading && !chainData) {
    return (
      <div className="flex items-center justify-center h-full text-text-secondary text-sm">
        <div className="flex items-center gap-2">
          <div className="w-4 h-4 border-2 border-accent-blue border-t-transparent rounded-full animate-spin" />
          Loading option chain...
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex items-center justify-center h-full text-accent-red text-sm">
        {error}
      </div>
    );
  }

  if (!chainData || chainData.strikes.length === 0) {
    return (
      <div className="flex items-center justify-center h-full text-text-muted text-sm">
        No option chain data available
      </div>
    );
  }

  const { strikes: chainStrikes, atmStrike, pcr, totalCeOi, totalPeOi } = chainData;

  // Find max OI for highlighting
  const maxCeOi = Math.max(...chainStrikes.map((s) => s.ceOi));
  const maxPeOi = Math.max(...chainStrikes.map((s) => s.peOi));

  return (
    <div className="flex flex-col h-full">
      {/* Summary bar */}
      <div className="flex items-center gap-4 px-3 py-1.5 bg-surface-2 border-b border-surface-3 text-xs">
        <span className="text-text-secondary">
          PCR: <span className="text-text-primary font-mono font-semibold">{pcr.toFixed(2)}</span>
        </span>
        <span className="text-text-secondary">
          CE OI: <span className="text-text-primary font-mono">{formatCompact(totalCeOi)}</span>
        </span>
        <span className="text-text-secondary">
          PE OI: <span className="text-text-primary font-mono">{formatCompact(totalPeOi)}</span>
        </span>
        <span className="text-text-secondary">
          ATM: <span className="text-accent-blue font-mono font-semibold">{atmStrike}</span>
        </span>
      </div>

      {/* Table */}
      <div className="flex-1 overflow-auto scrollbar-thin">
        <table className="w-full text-xs font-mono">
          <thead className="sticky top-0 bg-surface-1 z-10">
            <tr className="text-text-muted">
              {/* CE side */}
              <th className="px-2 py-1.5 text-right font-medium">OI</th>
              <th className="px-2 py-1.5 text-right font-medium">OI Chg</th>
              <th className="px-2 py-1.5 text-right font-medium">Vol</th>
              <th className="px-2 py-1.5 text-right font-medium">IV</th>
              <th className="px-2 py-1.5 text-right font-medium">Delta</th>
              <th className="px-2 py-1.5 text-right font-medium text-accent-green">CE LTP</th>
              {/* Strike */}
              <th className="px-3 py-1.5 text-center font-semibold text-text-primary bg-surface-2">
                Strike
              </th>
              {/* PE side */}
              <th className="px-2 py-1.5 text-left font-medium text-accent-red">PE LTP</th>
              <th className="px-2 py-1.5 text-left font-medium">Delta</th>
              <th className="px-2 py-1.5 text-left font-medium">IV</th>
              <th className="px-2 py-1.5 text-left font-medium">Vol</th>
              <th className="px-2 py-1.5 text-left font-medium">OI Chg</th>
              <th className="px-2 py-1.5 text-left font-medium">OI</th>
            </tr>
          </thead>
          <tbody>
            {chainStrikes.map((s) => {
              const isAtm = s.strike === atmStrike;
              const isSelected = s.strike === strike;
              const isItmCe = s.strike < atmStrike;
              const isItmPe = s.strike > atmStrike;

              return (
                <tr
                  key={s.strike}
                  onClick={() => setStrike(s.strike)}
                  className={`cursor-pointer transition-colors hover:bg-surface-2/50 ${
                    isSelected ? "bg-accent-blue/10 ring-1 ring-accent-blue/30" : ""
                  } ${isAtm ? "bg-surface-2" : ""}`}
                >
                  {/* CE OI */}
                  <td className="px-2 py-1 text-right">
                    <OIHighlighter value={s.ceOi} max={maxCeOi} side="ce">
                      {formatCompact(s.ceOi)}
                    </OIHighlighter>
                  </td>
                  {/* CE OI Change */}
                  <td className={`px-2 py-1 text-right ${s.ceOiChange > 0 ? "text-accent-green" : s.ceOiChange < 0 ? "text-accent-red" : "text-text-muted"}`}>
                    {s.ceOiChange > 0 ? "+" : ""}{formatCompact(s.ceOiChange)}
                  </td>
                  {/* CE Volume */}
                  <td className="px-2 py-1 text-right text-text-secondary">{formatCompact(s.ceVolume)}</td>
                  {/* CE IV */}
                  <td className="px-2 py-1 text-right text-text-secondary">
                    {s.ceIv > 0 ? (s.ceIv * 100).toFixed(1) : "-"}
                  </td>
                  {/* CE Delta */}
                  <td className="px-2 py-1 text-right text-text-secondary">
                    {s.ceDelta ? s.ceDelta.toFixed(2) : "-"}
                  </td>
                  {/* CE LTP */}
                  <td className={`px-2 py-1 text-right font-semibold ${isItmCe ? "bg-accent-green/5" : ""} text-text-primary`}>
                    {s.ceLtp > 0 ? formatINRDecimal(s.ceLtp) : "-"}
                  </td>
                  {/* Strike */}
                  <td className={`px-3 py-1 text-center font-semibold bg-surface-2 ${isAtm ? "text-accent-blue" : "text-text-primary"}`}>
                    {s.strike}
                  </td>
                  {/* PE LTP */}
                  <td className={`px-2 py-1 text-left font-semibold ${isItmPe ? "bg-accent-red/5" : ""} text-text-primary`}>
                    {s.peLtp > 0 ? formatINRDecimal(s.peLtp) : "-"}
                  </td>
                  {/* PE Delta */}
                  <td className="px-2 py-1 text-left text-text-secondary">
                    {s.peDelta ? s.peDelta.toFixed(2) : "-"}
                  </td>
                  {/* PE IV */}
                  <td className="px-2 py-1 text-left text-text-secondary">
                    {s.peIv > 0 ? (s.peIv * 100).toFixed(1) : "-"}
                  </td>
                  {/* PE Volume */}
                  <td className="px-2 py-1 text-left text-text-secondary">{formatCompact(s.peVolume)}</td>
                  {/* PE OI Change */}
                  <td className={`px-2 py-1 text-left ${s.peOiChange > 0 ? "text-accent-green" : s.peOiChange < 0 ? "text-accent-red" : "text-text-muted"}`}>
                    {s.peOiChange > 0 ? "+" : ""}{formatCompact(s.peOiChange)}
                  </td>
                  {/* PE OI */}
                  <td className="px-2 py-1 text-left">
                    <OIHighlighter value={s.peOi} max={maxPeOi} side="pe">
                      {formatCompact(s.peOi)}
                    </OIHighlighter>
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
