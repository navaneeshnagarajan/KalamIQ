import { Wallet } from "lucide-react";
import { useFunds } from "@/hooks/use-positions";
import { formatINR, pnlColor, pnlSign } from "@/lib/format";
import { cn } from "@/lib/cn";

export function FundsBar() {
  const { data: funds, isLoading } = useFunds();

  if (isLoading || !funds) {
    return (
      <div className="flex items-center gap-2 px-3 py-1.5 text-xs text-dim border-t border-cosmic-border">
        <Wallet size={12} />
        <span>Loading funds...</span>
      </div>
    );
  }

  const totalPnl = funds.realizedPnl + funds.unrealizedPnl;

  return (
    <div className="flex items-center gap-4 px-3 py-1.5 text-xs border-t border-cosmic-border bg-nebula/50">
      <div className="flex items-center gap-1.5">
        <Wallet size={12} className="text-nova-cyan" />
        <span className="text-moonlight">Available:</span>
        <span className="font-mono text-star-white">
          {formatINR(funds.availableMargin)}
        </span>
      </div>
      <div className="flex items-center gap-1.5">
        <span className="text-moonlight">Used:</span>
        <span className="font-mono text-moonlight">
          {formatINR(funds.usedMargin)}
        </span>
      </div>
      <div className="flex items-center gap-1.5">
        <span className="text-moonlight">Day P&amp;L:</span>
        <span className={cn("font-mono font-medium", pnlColor(totalPnl))}>
          {pnlSign(totalPnl)}
          {formatINR(Math.abs(totalPnl))}
        </span>
      </div>
    </div>
  );
}
