/**
 * Position, order book, trade book, and funds polling.
 * Polls at intervals defined in CONFIG while the market is open.
 */

import { useCallback, useEffect, useRef } from "react";
import { useOpenAlgoREST } from "./useOpenAlgoREST";
import { usePositionStore } from "../store/positionStore";
import { useTradingStore } from "../store/tradingStore";
import { CONFIG, isMarketOpen } from "../config";

export function usePositions() {
  const {
    fetchPositions,
    fetchOrders,
    fetchTrades,
    fetchFunds,
  } = useOpenAlgoREST();

  const setPositions = usePositionStore((s) => s.setPositions);
  const setOrders = usePositionStore((s) => s.setOrders);
  const setTrades = usePositionStore((s) => s.setTrades);
  const setFunds = usePositionStore((s) => s.setFunds);
  const setLoadingPositions = usePositionStore((s) => s.setLoadingPositions);
  const setLoadingOrders = usePositionStore((s) => s.setLoadingOrders);
  const setLoadingTrades = usePositionStore((s) => s.setLoadingTrades);
  const setLoadingFunds = usePositionStore((s) => s.setLoadingFunds);
  const updateDailyPnl = useTradingStore((s) => s.updateDailyPnl);

  const positionTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const orderTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const tradeTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const fundTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const pollPositions = useCallback(async () => {
    if (!CONFIG.OPENALGO_API_KEY) return;

    try {
      setLoadingPositions(true);
      const positions = await fetchPositions();
      setPositions(positions);

      // Update daily P&L for loss limit check
      const totalPnl = positions.reduce(
        (sum, p) => sum + p.pnl + p.unrealizedPnl,
        0,
      );
      updateDailyPnl(totalPnl);
    } catch (err) {
      console.error("[Strilox] Position fetch error:", err);
    }
  }, [fetchPositions, setPositions, setLoadingPositions, updateDailyPnl]);

  const pollOrders = useCallback(async () => {
    if (!CONFIG.OPENALGO_API_KEY) return;

    try {
      setLoadingOrders(true);
      const orders = await fetchOrders();
      setOrders(orders);
    } catch (err) {
      console.error("[Strilox] Order fetch error:", err);
    }
  }, [fetchOrders, setOrders, setLoadingOrders]);

  const pollTrades = useCallback(async () => {
    if (!CONFIG.OPENALGO_API_KEY) return;

    try {
      setLoadingTrades(true);
      const trades = await fetchTrades();
      setTrades(trades);
    } catch (err) {
      console.error("[Strilox] Trade fetch error:", err);
    }
  }, [fetchTrades, setTrades, setLoadingTrades]);

  const pollFunds = useCallback(async () => {
    if (!CONFIG.OPENALGO_API_KEY) return;

    try {
      setLoadingFunds(true);
      const funds = await fetchFunds();
      setFunds(funds);
    } catch (err) {
      console.error("[Strilox] Funds fetch error:", err);
    }
  }, [fetchFunds, setFunds, setLoadingFunds]);

  /** Start all polling timers */
  const startPolling = useCallback(() => {
    // Immediate fetch
    pollPositions();
    pollOrders();
    pollTrades();
    pollFunds();

    // Set up intervals
    positionTimerRef.current = setInterval(pollPositions, CONFIG.POLL_POSITIONS);
    orderTimerRef.current = setInterval(pollOrders, CONFIG.POLL_ORDERS);
    tradeTimerRef.current = setInterval(pollTrades, CONFIG.POLL_TRADES);
    fundTimerRef.current = setInterval(pollFunds, CONFIG.POLL_FUNDS);
  }, [pollPositions, pollOrders, pollTrades, pollFunds]);

  /** Stop all polling timers */
  const stopPolling = useCallback(() => {
    if (positionTimerRef.current) clearInterval(positionTimerRef.current);
    if (orderTimerRef.current) clearInterval(orderTimerRef.current);
    if (tradeTimerRef.current) clearInterval(tradeTimerRef.current);
    if (fundTimerRef.current) clearInterval(fundTimerRef.current);
    positionTimerRef.current = null;
    orderTimerRef.current = null;
    tradeTimerRef.current = null;
    fundTimerRef.current = null;
  }, []);

  // Auto-start polling on mount, auto-stop on unmount
  useEffect(() => {
    startPolling();
    return stopPolling;
  }, [startPolling, stopPolling]);

  return {
    pollPositions,
    pollOrders,
    pollTrades,
    pollFunds,
    startPolling,
    stopPolling,
  };
}
