/**
 * Strike selector — ATM detection + quick strike jump.
 * Provides a compact control to navigate strikes.
 */

import { useTradingStore } from "../store/tradingStore";
import { getStrikesAround, getStrikeStep, roundToStrike } from "../utils/symbols";

export function StrikeSelector() {
  const underlying = useTradingStore((s) => s.underlying);
  const strike = useTradingStore((s) => s.strike);
  const spotPrice = useTradingStore((s) => s.spotPrice);
  const setStrike = useTradingStore((s) => s.setStrike);
  const moveStrike = useTradingStore((s) => s.moveStrike);

  const step = getStrikeStep(underlying);
  const atm = spotPrice > 0 ? roundToStrike(spotPrice, underlying) : strike;
  const strikesAbove = 5;
  const strikesBelow = 5;
  const nearbyStrikes = getStrikesAround(atm, underlying, strikesAbove);

  const jumpToATM = () => {
    if (spotPrice > 0) {
      setStrike(roundToStrike(spotPrice, underlying));
    }
  };

  return (
    <div className="flex flex-col gap-2 p-3 bg-surface-1 rounded-lg border border-surface-3">
      {/* ATM Jump */}
      <div className="flex items-center gap-2">
        <span className="text-xs text-text-secondary">Strike:</span>
        <button
          onClick={() => moveStrike("down")}
          className="w-6 h-6 flex items-center justify-center text-sm bg-surface-2 hover:bg-surface-3 rounded text-text-primary transition-colors"
        >
          -
        </button>
        <span className="text-sm font-mono font-semibold text-text-primary min-w-[4rem] text-center">
          {strike}
        </span>
        <button
          onClick={() => moveStrike("up")}
          className="w-6 h-6 flex items-center justify-center text-sm bg-surface-2 hover:bg-surface-3 rounded text-text-primary transition-colors"
        >
          +
        </button>
        <button
          onClick={jumpToATM}
          className="px-2 py-0.5 text-[10px] font-semibold bg-accent-blue/20 text-accent-blue rounded hover:bg-accent-blue/30 transition-colors"
        >
          ATM
        </button>
        {spotPrice > 0 && strike !== atm && (
          <span className="text-[10px] text-text-muted">
            ({strike > atm ? "+" : ""}{((strike - atm) / step).toFixed(0)} strikes from ATM)
          </span>
        )}
      </div>

      {/* Quick strike buttons */}
      <div className="flex items-center gap-0.5 flex-wrap">
        {nearbyStrikes.map((s) => {
          const isAtm = s === atm;
          const isSelected = s === strike;

          return (
            <button
              key={s}
              onClick={() => setStrike(s)}
              className={`px-2 py-0.5 text-[10px] font-mono rounded transition-colors ${
                isSelected
                  ? "bg-accent-blue text-white font-semibold"
                  : isAtm
                    ? "bg-accent-blue/20 text-accent-blue"
                    : "bg-surface-2 text-text-secondary hover:bg-surface-3"
              }`}
            >
              {s}
            </button>
          );
        })}
      </div>
    </div>
  );
}
