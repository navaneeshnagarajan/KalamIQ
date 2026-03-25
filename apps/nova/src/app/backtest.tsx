import { createFileRoute } from "@tanstack/react-router";
import { FlaskConical } from "lucide-react";

export const Route = createFileRoute("/backtest")({
  component: BacktestPage,
});

function BacktestPage() {
  return (
    <div>
      <div className="flex items-center gap-3 mb-6">
        <FlaskConical size={22} className="text-nova-cyan" />
        <h1 className="text-2xl font-bold text-star-white">Backtest Lab</h1>
      </div>
      <div className="cosmic-card p-8 text-center">
        <p className="text-moonlight">
          Historical strategy backtesting — coming in Phase 2
        </p>
        <p className="mt-2 text-dim text-sm">
          5yr expired options data · Equity curves · Drawdown · Sharpe
        </p>
      </div>
    </div>
  );
}
