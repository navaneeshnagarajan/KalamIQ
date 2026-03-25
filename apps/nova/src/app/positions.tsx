import { createFileRoute } from "@tanstack/react-router";
import { Briefcase, AlertTriangle } from "lucide-react";
import { useState } from "react";
import { PositionTable } from "@/components/trading/position-table";
import { OrderBook } from "@/components/trading/order-book";
import { FundsBar } from "@/components/trading/funds-bar";
import { useKillSwitch } from "@/hooks/use-positions";
import { toast } from "sonner";

export const Route = createFileRoute("/positions")({
  component: PositionsPage,
});

function PositionsPage() {
  const [activeTab, setActiveTab] = useState<"positions" | "orders">(
    "positions"
  );
  const killSwitch = useKillSwitch();
  const [showKillConfirm, setShowKillConfirm] = useState(false);

  const handleKillSwitch = () => {
    const key = `kill_${Date.now()}`;
    killSwitch.mutate(key, {
      onSuccess: () => {
        toast.success("Kill switch activated. All positions closed.");
        setShowKillConfirm(false);
      },
      onError: (err) => {
        toast.error(`Kill switch failed: ${err.message}`);
      },
    });
  };

  return (
    <div className="flex flex-col h-[calc(100vh-56px)]">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-2 border-b border-cosmic-border">
        <div className="flex items-center gap-3">
          <Briefcase size={18} className="text-nova-cyan" />
          <span className="text-sm font-semibold text-star-white">
            Positions &amp; Orders
          </span>
          <div className="flex gap-1 ml-4">
            <button
              onClick={() => setActiveTab("positions")}
              className={`px-3 py-1 text-xs rounded transition-colors ${
                activeTab === "positions"
                  ? "bg-nova-cyan/10 text-nova-cyan"
                  : "text-moonlight hover:text-star-white"
              }`}
            >
              Positions
            </button>
            <button
              onClick={() => setActiveTab("orders")}
              className={`px-3 py-1 text-xs rounded transition-colors ${
                activeTab === "orders"
                  ? "bg-nova-cyan/10 text-nova-cyan"
                  : "text-moonlight hover:text-star-white"
              }`}
            >
              Orders
            </button>
          </div>
        </div>

        {/* Kill switch */}
        {!showKillConfirm ? (
          <button
            onClick={() => setShowKillConfirm(true)}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs rounded-lg border border-loss/30 text-loss hover:bg-loss/10 transition-colors"
          >
            <AlertTriangle size={14} />
            Kill Switch
          </button>
        ) : (
          <div className="flex items-center gap-2">
            <span className="text-xs text-loss">Close ALL positions?</span>
            <button
              onClick={handleKillSwitch}
              disabled={killSwitch.isPending}
              className="px-3 py-1 text-xs rounded bg-loss text-star-white hover:bg-loss/80 disabled:opacity-50"
            >
              {killSwitch.isPending ? "Closing..." : "CONFIRM"}
            </button>
            <button
              onClick={() => setShowKillConfirm(false)}
              className="px-3 py-1 text-xs rounded text-moonlight hover:text-star-white"
            >
              Cancel
            </button>
          </div>
        )}
      </div>

      {/* Content */}
      <div className="flex-1 overflow-auto cosmic-card m-2 min-h-0">
        {activeTab === "positions" ? <PositionTable /> : <OrderBook />}
      </div>

      {/* Funds */}
      <FundsBar />
    </div>
  );
}
