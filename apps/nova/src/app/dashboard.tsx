import { createFileRoute } from "@tanstack/react-router";
import { Group, Panel, Separator } from "react-resizable-panels";
import { MultiChart } from "@/components/charts/multi-chart";
import { Watchlist } from "@/components/trading/watchlist";
import { PositionTable } from "@/components/trading/position-table";
import { OrderEntry } from "@/components/trading/order-entry";
import { OrderBook } from "@/components/trading/order-book";
import { FundsBar } from "@/components/trading/funds-bar";
import { useState } from "react";

export const Route = createFileRoute("/dashboard")({
  component: DashboardPage,
});

/**
 * Dashboard -- Multi-panel resizable trading grid.
 *
 * Layout (spec Section 6.2):
 * +-----------------------+--------------+
 * |                       |  Watchlist   |
 * |   Main Chart          |  + Order     |
 * |   (TradingView)       |  Entry       |
 * |                       +--------------+
 * |                       |  (right col) |
 * +-----------------------+              |
 * |  Positions & P&L      |              |
 * |  (tabbed)             |              |
 * +-----------------------+--------------+
 * +------ Funds Bar -----------------------+
 */
function DashboardPage() {
  const [activeTab, setActiveTab] = useState<"positions" | "orders">(
    "positions"
  );

  return (
    <div className="flex flex-col h-[calc(100vh-56px)]">
      {/* Main resizable grid */}
      <Group orientation="horizontal" className="flex-1 min-h-0">
        {/* Left column: Chart + Positions */}
        <Panel defaultSize={70} minSize={40}>
          <Group orientation="vertical" className="h-full">
            {/* Chart panel */}
            <Panel defaultSize={65} minSize={30}>
              <div className="h-full cosmic-card overflow-hidden">
                <MultiChart layout="single" chartHeight={500} />
              </div>
            </Panel>

            <Separator className="h-1 my-0.5 group relative flex items-center justify-center">
              <div className="h-0.5 w-8 rounded-full bg-cosmic-border group-hover:bg-nova-purple/50 group-active:bg-nova-purple transition-colors" />
            </Separator>

            {/* Positions / Orders tabs */}
            <Panel defaultSize={35} minSize={15}>
              <div className="h-full cosmic-card overflow-hidden flex flex-col">
                <div className="flex items-center gap-1 px-3 py-1.5 border-b border-cosmic-border shrink-0">
                  <button
                    onClick={() => setActiveTab("positions")}
                    className={`px-2 py-1 text-xs rounded transition-colors ${
                      activeTab === "positions"
                        ? "bg-nova-cyan/10 text-nova-cyan"
                        : "text-moonlight hover:text-star-white"
                    }`}
                  >
                    Positions
                  </button>
                  <button
                    onClick={() => setActiveTab("orders")}
                    className={`px-2 py-1 text-xs rounded transition-colors ${
                      activeTab === "orders"
                        ? "bg-nova-cyan/10 text-nova-cyan"
                        : "text-moonlight hover:text-star-white"
                    }`}
                  >
                    Orders
                  </button>
                </div>
                <div className="flex-1 overflow-auto">
                  {activeTab === "positions" ? (
                    <PositionTable />
                  ) : (
                    <OrderBook />
                  )}
                </div>
              </div>
            </Panel>
          </Group>
        </Panel>

        <Separator className="w-1 mx-0.5 group relative flex items-center justify-center">
          <div className="w-0.5 h-8 rounded-full bg-cosmic-border group-hover:bg-nova-purple/50 group-active:bg-nova-purple transition-colors" />
        </Separator>

        {/* Right column: Watchlist + Order Entry */}
        <Panel defaultSize={30} minSize={20} maxSize={40}>
          <Group orientation="vertical" className="h-full">
            {/* Watchlist */}
            <Panel defaultSize={40} minSize={20}>
              <div className="h-full cosmic-card overflow-hidden">
                <Watchlist />
              </div>
            </Panel>

            <Separator className="h-1 my-0.5 group relative flex items-center justify-center">
              <div className="h-0.5 w-8 rounded-full bg-cosmic-border group-hover:bg-nova-purple/50 group-active:bg-nova-purple transition-colors" />
            </Separator>

            {/* Order Entry */}
            <Panel defaultSize={60} minSize={25}>
              <div className="h-full cosmic-card overflow-hidden overflow-y-auto">
                <OrderEntry />
              </div>
            </Panel>
          </Group>
        </Panel>
      </Group>

      {/* Bottom funds bar */}
      <FundsBar />
    </div>
  );
}
