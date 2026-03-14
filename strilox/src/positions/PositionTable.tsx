/**
 * Open positions table with live MTM P&L.
 * Supports closing individual positions via the X button.
 */

import { useCallback, useState } from "react";
import { usePositionStore } from "../store/positionStore";
import { useTradingStore } from "../store/tradingStore";
import { useOpenAlgoREST } from "../hooks/useOpenAlgoREST";
import { formatINR, formatINRDecimal, formatQtyWithLots } from "../utils/formatting";
import { parseOptionSymbol } from "../utils/symbols";
import { playOrderPlaced, playOrderRejected } from "../utils/sound";
import { useSettingsStore } from "../store/settingsStore";

export function PositionTable() {
  const positions = usePositionStore((s) => s.positions);
  const totalMtm = usePositionStore((s) => s.totalMtm);
  const totalRealized = usePositionStore((s) => s.totalRealized);
  const netPnl = usePositionStore((s) => s.netPnl);
  const loadingPositions = usePositionStore((s) => s.loadingPositions);
  const underlying = useTradingStore((s) => s.underlying);
  const tradingEnabled = useTradingStore((s) => s.tradingEnabled);
  const soundEnabled = useSettingsStore((s) => s.soundEnabled);

  const { closePosition } = useOpenAlgoREST();
  const [closingSymbol, setClosingSymbol] = useState<string | null>(null);

  const handleClose = useCallback(
    async (symbol: string, exchange: string, product: "MIS" | "NRML") => {
      if (!tradingEnabled) return;

      setClosingSymbol(symbol);
      try {
        const resp = await closePosition(symbol, exchange, product);
        if (soundEnabled) playOrderPlaced();
      } catch {
        if (soundEnabled) playOrderRejected();
      } finally {
        setClosingSymbol(null);
      }
    },
    [closePosition, tradingEnabled, soundEnabled],
  );

  const openPositions = positions.filter((p) => p.quantity !== 0);

  return (
    <div className="flex flex-col h-full">
      {/* Table */}
      <div className="flex-1 overflow-auto scrollbar-thin">
        <table className="w-full text-xs font-mono">
          <thead className="sticky top-0 bg-surface-1 z-10">
            <tr className="text-text-muted">
              <th className="px-2 py-1.5 text-left font-medium">Symbol</th>
              <th className="px-2 py-1.5 text-right font-medium">Qty</th>
              <th className="px-2 py-1.5 text-right font-medium">Avg</th>
              <th className="px-2 py-1.5 text-right font-medium">LTP</th>
              <th className="px-2 py-1.5 text-right font-medium">P&L</th>
              <th className="px-2 py-1.5 text-right font-medium">MTM</th>
              <th className="px-2 py-1.5 text-center font-medium">Action</th>
            </tr>
          </thead>
          <tbody>
            {openPositions.length === 0 && (
              <tr>
                <td colSpan={7} className="px-2 py-4 text-center text-text-muted">
                  {loadingPositions ? "Loading..." : "No open positions"}
                </td>
              </tr>
            )}
            {openPositions.map((pos) => {
              const parsed = parseOptionSymbol(pos.symbol);
              const displaySymbol = parsed
                ? `${parsed.underlying} ${parsed.optionType} ${parsed.strike}`
                : pos.symbol;
              const isLong = pos.quantity > 0;
              const mtmColor = pos.unrealizedPnl >= 0 ? "text-accent-green" : "text-accent-red";
              const pnlColor = pos.pnl >= 0 ? "text-accent-green" : "text-accent-red";
              const isClosing = closingSymbol === pos.symbol;

              return (
                <tr
                  key={`${pos.symbol}-${pos.product}`}
                  className="hover:bg-surface-2/50 transition-colors"
                >
                  <td className="px-2 py-1.5 text-left">
                    <div className="flex items-center gap-1.5">
                      <span
                        className={`text-[9px] font-bold px-1 rounded ${
                          isLong
                            ? "bg-accent-green/20 text-accent-green"
                            : "bg-accent-red/20 text-accent-red"
                        }`}
                      >
                        {isLong ? "LONG" : "SHORT"}
                      </span>
                      <span className="text-text-primary">{displaySymbol}</span>
                      <span className="text-text-muted text-[10px]">{pos.product}</span>
                    </div>
                  </td>
                  <td className="px-2 py-1.5 text-right text-text-primary">
                    {formatQtyWithLots(pos.quantity, underlying)}
                  </td>
                  <td className="px-2 py-1.5 text-right text-text-secondary">
                    {formatINRDecimal(pos.averagePrice)}
                  </td>
                  <td className="px-2 py-1.5 text-right text-text-primary">
                    {formatINRDecimal(pos.ltp)}
                  </td>
                  <td className={`px-2 py-1.5 text-right ${pnlColor}`}>
                    {formatINR(pos.pnl, true)}
                  </td>
                  <td className={`px-2 py-1.5 text-right font-semibold ${mtmColor}`}>
                    {formatINR(pos.unrealizedPnl, true)}
                  </td>
                  <td className="px-2 py-1.5 text-center">
                    <button
                      onClick={() => handleClose(pos.symbol, pos.exchange, pos.product)}
                      disabled={!tradingEnabled || isClosing}
                      className={`px-2 py-0.5 text-[10px] font-semibold rounded transition-colors ${
                        tradingEnabled && !isClosing
                          ? "bg-accent-red/20 text-accent-red hover:bg-accent-red/30"
                          : "bg-surface-3 text-text-muted cursor-not-allowed"
                      }`}
                    >
                      {isClosing ? "..." : "EXIT"}
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Summary footer */}
      <div className="flex items-center justify-between px-3 py-1.5 bg-surface-2 border-t border-surface-3 text-xs">
        <span className="text-text-secondary">
          {openPositions.length} position{openPositions.length !== 1 ? "s" : ""}
        </span>
        <div className="flex items-center gap-4">
          <span className="text-text-secondary">
            Realized:{" "}
            <span className={totalRealized >= 0 ? "text-accent-green" : "text-accent-red"}>
              {formatINR(totalRealized, true)}
            </span>
          </span>
          <span className="text-text-secondary">
            MTM:{" "}
            <span className={`font-semibold ${totalMtm >= 0 ? "text-accent-green" : "text-accent-red"}`}>
              {formatINR(totalMtm, true)}
            </span>
          </span>
          <span className="text-text-secondary">
            Net:{" "}
            <span className={`font-semibold ${netPnl >= 0 ? "text-accent-green" : "text-accent-red"}`}>
              {formatINR(netPnl, true)}
            </span>
          </span>
        </div>
      </div>
    </div>
  );
}
