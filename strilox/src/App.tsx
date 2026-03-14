/**
 * Strilox main layout shell.
 *
 * Layout:
 *   Header bar (underlying, expiry, strike, qty, trading toggle, margin)
 *   Position strip (compact active positions)
 *   Chart grid (3-panel CE|Spot|PE)
 *   Order panel + Quick actions
 *   Bottom tabs (Positions | Orders | Trades | Option Chain)
 */

import { useEffect } from "react";
import { ChartGrid } from "./charts/ChartGrid";
import { OrderPanel } from "./scalper/OrderPanel";
import { QuickActions } from "./scalper/QuickActions";
import { KeyboardTrader } from "./scalper/KeyboardTrader";
import { PositionStrip } from "./scalper/PositionStrip";
import { PositionTable } from "./positions/PositionTable";
import { OrderBook } from "./positions/OrderBook";
import { TradeBook } from "./positions/TradeBook";
import { FundsBar } from "./positions/FundsBar";
import { OptionChain } from "./optionchain/OptionChain";
import { StrikeSelector } from "./optionchain/StrikeSelector";
import { useTradingStore } from "./store/tradingStore";
import { useSettingsStore } from "./store/settingsStore";
import { usePositions } from "./hooks/usePositions";
import { useOpenAlgoWS } from "./hooks/useOpenAlgoWS";
import { CONFIG, isMarketOpen } from "./config";
import { formatINR } from "./utils/formatting";
import { parseExpiryLabel } from "./utils/symbols";
import type { Underlying } from "./types/market";

const UNDERLYINGS: Underlying[] = ["NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY"];

export function App() {
  const tradingEnabled = useTradingStore((s) => s.tradingEnabled);
  const underlying = useTradingStore((s) => s.underlying);
  const expiry = useTradingStore((s) => s.expiry);
  const strike = useTradingStore((s) => s.strike);
  const spotPrice = useTradingStore((s) => s.spotPrice);
  const lots = useTradingStore((s) => s.lots);
  const quantity = useTradingStore((s) => s.quantity);
  const dailyPnl = useTradingStore((s) => s.dailyPnl);
  const lossLimitBreached = useTradingStore((s) => s.lossLimitBreached);
  const setUnderlying = useTradingStore((s) => s.setUnderlying);
  const setExpiry = useTradingStore((s) => s.setExpiry);
  const toggleTrading = useTradingStore((s) => s.toggleTrading);

  const activeBottomTab = useSettingsStore((s) => s.activeBottomTab);
  const setActiveBottomTab = useSettingsStore((s) => s.setActiveBottomTab);

  // Initialize polling
  usePositions();

  // Initialize WebSocket
  const { connectWS } = useOpenAlgoWS();
  useEffect(() => {
    connectWS();
  }, [connectWS]);

  const marketOpen = isMarketOpen();

  return (
    <div className="h-screen flex flex-col bg-surface-0 text-text-primary select-none-trading overflow-hidden">
      {/* Keyboard handler (invisible) */}
      <KeyboardTrader />

      {/* ─── Header Bar ─────────────────────────────────────────────── */}
      <header className="flex items-center gap-3 px-3 py-1.5 bg-surface-1 border-b border-surface-3 shrink-0">
        {/* Logo */}
        <div className="flex items-center gap-1.5 mr-2">
          <img src="/favicon.svg" alt="Strilox" className="w-5 h-5" />
          <span className="text-sm font-semibold tracking-tight text-text-primary">
            Strilox
          </span>
        </div>

        {/* Underlying selector */}
        <select
          value={underlying}
          onChange={(e) => setUnderlying(e.target.value as Underlying)}
          className="px-2 py-1 text-xs font-mono bg-surface-2 border border-surface-3 rounded text-text-primary cursor-pointer"
        >
          {UNDERLYINGS.map((u) => (
            <option key={u} value={u}>{u}</option>
          ))}
        </select>

        {/* Expiry selector */}
        <div className="flex items-center gap-1">
          <input
            type="text"
            value={expiry}
            onChange={(e) => setExpiry(e.target.value.toUpperCase())}
            placeholder="28MAR26"
            className="w-20 px-2 py-1 text-xs font-mono bg-surface-2 border border-surface-3 rounded text-text-primary text-center"
          />
          <span className="text-[10px] text-text-muted">{parseExpiryLabel(expiry)}</span>
        </div>

        {/* Strike display */}
        <div className="flex items-center gap-1 px-2 py-0.5 bg-surface-2 rounded border border-surface-3">
          <span className="text-[10px] text-text-muted">STR:</span>
          <span className="text-xs font-mono font-semibold text-accent-blue">{strike}</span>
        </div>

        {/* Qty display */}
        <div className="flex items-center gap-1 px-2 py-0.5 bg-surface-2 rounded border border-surface-3">
          <span className="text-[10px] text-text-muted">QTY:</span>
          <span className="text-xs font-mono text-text-primary">{lots}L ({quantity})</span>
        </div>

        {/* Spot price */}
        {spotPrice > 0 && (
          <div className="flex items-center gap-1">
            <span className="text-[10px] text-text-muted">SPOT:</span>
            <span className="text-xs font-mono font-semibold text-text-primary">
              {spotPrice.toLocaleString("en-IN")}
            </span>
          </div>
        )}

        {/* Spacer */}
        <div className="flex-1" />

        {/* Funds */}
        <FundsBar />

        {/* Daily P&L */}
        <div className="flex items-center gap-1 px-2 py-0.5 bg-surface-2 rounded border border-surface-3">
          <span className="text-[10px] text-text-muted">P&L:</span>
          <span
            className={`text-xs font-mono font-semibold ${
              dailyPnl >= 0 ? "text-accent-green" : "text-accent-red"
            }`}
          >
            {formatINR(dailyPnl, true)}
          </span>
        </div>

        {/* Market status */}
        <div className="flex items-center gap-1">
          <div
            className={`w-2 h-2 rounded-full ${
              marketOpen ? "bg-accent-green animate-pulse" : "bg-accent-red"
            }`}
          />
          <span className="text-[10px] text-text-muted">
            {marketOpen ? "LIVE" : "CLOSED"}
          </span>
        </div>

        {/* Trading toggle */}
        <button
          onClick={toggleTrading}
          disabled={lossLimitBreached}
          className={`px-3 py-1 text-xs font-semibold rounded-md transition-all ${
            tradingEnabled
              ? "bg-accent-green text-white shadow-[0_0_12px_rgba(0,200,83,0.3)]"
              : lossLimitBreached
                ? "bg-accent-red/20 text-accent-red cursor-not-allowed"
                : "bg-surface-3 text-text-muted hover:text-text-secondary"
          }`}
        >
          {tradingEnabled ? "TRADING ON" : lossLimitBreached ? "LOSS LIMIT" : "TRADING OFF"}
        </button>
      </header>

      {/* ─── Position Strip ─────────────────────────────────────────── */}
      <PositionStrip />

      {/* ─── Main Content ───────────────────────────────────────────── */}
      <div className="flex-1 min-h-0 flex flex-col">
        {/* Chart Grid */}
        <ChartGrid />

        {/* Order Panel + Quick Actions */}
        <OrderPanel />
        <QuickActions />

        {/* ─── Bottom Tabs ────────────────────────────────────────── */}
        <div className="flex flex-col h-52 shrink-0 border-t border-surface-3">
          {/* Tab headers */}
          <div className="flex bg-surface-1 border-b border-surface-3">
            {(
              [
                { key: "positions", label: "Positions" },
                { key: "orders", label: "Orders" },
                { key: "trades", label: "Trades" },
                { key: "optionchain", label: "Option Chain" },
              ] as const
            ).map((tab) => (
              <button
                key={tab.key}
                onClick={() => setActiveBottomTab(tab.key)}
                className={`px-4 py-1.5 text-xs font-semibold transition-colors ${
                  activeBottomTab === tab.key
                    ? "text-accent-blue border-b-2 border-accent-blue bg-surface-2"
                    : "text-text-muted hover:text-text-secondary"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {/* Tab content */}
          <div className="flex-1 min-h-0 overflow-hidden">
            {activeBottomTab === "positions" && <PositionTable />}
            {activeBottomTab === "orders" && <OrderBook />}
            {activeBottomTab === "trades" && <TradeBook />}
            {activeBottomTab === "optionchain" && <OptionChain />}
          </div>
        </div>
      </div>

      {/* ─── Loss limit warning banner ──────────────────────────── */}
      {lossLimitBreached && (
        <div className="fixed top-0 left-0 right-0 bg-accent-red text-white text-center text-xs font-semibold py-1 z-50 animate-pulse">
          DAILY LOSS LIMIT BREACHED ({formatINR(CONFIG.DAILY_LOSS_LIMIT)}) — TRADING DISABLED
        </div>
      )}
    </div>
  );
}
