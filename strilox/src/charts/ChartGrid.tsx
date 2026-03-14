/**
 * 3-chart layout: CE (left) | Spot (center) | PE (right).
 * Responsive: side-by-side >= 1440px, 2+1 at 1024-1439px, single with tabs < 1024px.
 */

import { useState } from "react";
import { ChartPanel } from "./ChartPanel";
import { useTradingStore } from "../store/tradingStore";
import { useChartStore } from "../store/chartStore";
import { getOptionExchange, getSpotExchange, buildSpotSymbol } from "../utils/symbols";
import type { ChartRole } from "../types/chart";

export function ChartGrid() {
  const underlying = useTradingStore((s) => s.underlying);
  const ceSymbol = useTradingStore((s) => s.ceSymbol);
  const peSymbol = useTradingStore((s) => s.peSymbol);
  const strike = useTradingStore((s) => s.strike);
  const spotPrice = useTradingStore((s) => s.spotPrice);
  const ceLtp = useTradingStore((s) => s.ceLtp);
  const peLtp = useTradingStore((s) => s.peLtp);
  const focusedPanel = useTradingStore((s) => s.focusedPanel);

  const [mobileTab, setMobileTab] = useState<ChartRole>("spot");

  const spotSymbol = buildSpotSymbol(underlying);
  const spotExchange = getSpotExchange(underlying);
  const optionExchange = getOptionExchange(underlying);

  // Calculate change values (simplified — WS tick handler updates these)
  const ceChange = 0;
  const ceChangePercent = 0;
  const peChange = 0;
  const peChangePercent = 0;
  const spotChange = 0;
  const spotChangePercent = 0;

  const focusClasses = (role: ChartRole) =>
    role === focusedPanel
      ? "ring-1 ring-accent-blue/50"
      : "";

  return (
    <div className="flex-1 min-h-0">
      {/* Desktop: 3 charts side by side (>= 1440px) */}
      <div className="hidden 2xl:grid grid-cols-3 gap-1 h-full">
        <div
          className={`${focusClasses("ce")} rounded-lg`}
          onClick={() => useTradingStore.getState().setFocusedPanel("ce")}
        >
          <ChartPanel
            role="ce"
            symbol={ceSymbol}
            exchange={optionExchange}
            label={`CE ${strike}`}
            ltp={ceLtp}
            change={ceChange}
            changePercent={ceChangePercent}
          />
        </div>
        <div
          className={`${focusClasses("spot")} rounded-lg`}
          onClick={() => useTradingStore.getState().setFocusedPanel("spot")}
        >
          <ChartPanel
            role="spot"
            symbol={spotSymbol}
            exchange={spotExchange}
            label={`${underlying} Spot`}
            ltp={spotPrice}
            change={spotChange}
            changePercent={spotChangePercent}
          />
        </div>
        <div
          className={`${focusClasses("pe")} rounded-lg`}
          onClick={() => useTradingStore.getState().setFocusedPanel("pe")}
        >
          <ChartPanel
            role="pe"
            symbol={peSymbol}
            exchange={optionExchange}
            label={`PE ${strike}`}
            ltp={peLtp}
            change={peChange}
            changePercent={peChangePercent}
          />
        </div>
      </div>

      {/* Tablet: 2+1 layout (1024-1439px) */}
      <div className="hidden lg:grid 2xl:hidden grid-rows-[1fr_1fr] gap-1 h-full">
        <div className="grid grid-cols-2 gap-1">
          <div
            className={`${focusClasses("ce")} rounded-lg`}
            onClick={() => useTradingStore.getState().setFocusedPanel("ce")}
          >
            <ChartPanel
              role="ce"
              symbol={ceSymbol}
              exchange={optionExchange}
              label={`CE ${strike}`}
              ltp={ceLtp}
              change={ceChange}
              changePercent={ceChangePercent}
            />
          </div>
          <div
            className={`${focusClasses("pe")} rounded-lg`}
            onClick={() => useTradingStore.getState().setFocusedPanel("pe")}
          >
            <ChartPanel
              role="pe"
              symbol={peSymbol}
              exchange={optionExchange}
              label={`PE ${strike}`}
              ltp={peLtp}
              change={peChange}
              changePercent={peChangePercent}
            />
          </div>
        </div>
        <div
          className={`${focusClasses("spot")} rounded-lg`}
          onClick={() => useTradingStore.getState().setFocusedPanel("spot")}
        >
          <ChartPanel
            role="spot"
            symbol={spotSymbol}
            exchange={spotExchange}
            label={`${underlying} Spot`}
            ltp={spotPrice}
            change={spotChange}
            changePercent={spotChangePercent}
          />
        </div>
      </div>

      {/* Mobile: single chart with tab switcher (< 1024px) */}
      <div className="lg:hidden flex flex-col h-full">
        <div className="flex bg-surface-1 border-b border-surface-3">
          {(["ce", "spot", "pe"] as const).map((tab) => (
            <button
              key={tab}
              onClick={() => {
                setMobileTab(tab);
                useTradingStore.getState().setFocusedPanel(tab);
              }}
              className={`flex-1 px-3 py-2 text-xs font-semibold uppercase tracking-wider transition-colors ${
                mobileTab === tab
                  ? "text-accent-blue border-b-2 border-accent-blue bg-surface-2"
                  : "text-text-muted hover:text-text-secondary"
              }`}
            >
              {tab === "ce" ? `CE ${strike}` : tab === "pe" ? `PE ${strike}` : underlying}
            </button>
          ))}
        </div>
        <div className="flex-1 min-h-0">
          {mobileTab === "ce" && (
            <ChartPanel
              role="ce"
              symbol={ceSymbol}
              exchange={optionExchange}
              label={`CE ${strike}`}
              ltp={ceLtp}
              change={ceChange}
              changePercent={ceChangePercent}
            />
          )}
          {mobileTab === "spot" && (
            <ChartPanel
              role="spot"
              symbol={spotSymbol}
              exchange={spotExchange}
              label={`${underlying} Spot`}
              ltp={spotPrice}
              change={spotChange}
              changePercent={spotChangePercent}
            />
          )}
          {mobileTab === "pe" && (
            <ChartPanel
              role="pe"
              symbol={peSymbol}
              exchange={optionExchange}
              label={`PE ${strike}`}
              ltp={peLtp}
              change={peChange}
              changePercent={peChangePercent}
            />
          )}
        </div>
      </div>
    </div>
  );
}
