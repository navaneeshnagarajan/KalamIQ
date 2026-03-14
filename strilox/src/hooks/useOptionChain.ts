/**
 * Option chain polling + Greeks calculation.
 * Polls the OpenAlgo option chain endpoint every 3s when the OC panel is open.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import { useOpenAlgoREST } from "./useOpenAlgoREST";
import { useTradingStore } from "../store/tradingStore";
import { useSettingsStore } from "../store/settingsStore";
import { CONFIG } from "../config";
import type { OptionChainData, OptionStrike } from "../types/market";
import { calculateGreeks, approximateIV, timeToExpiry } from "../utils/greeks";
import { roundToStrike, getStrikesAround } from "../utils/symbols";

const RISK_FREE_RATE = 0.07; // 7% — RBI repo rate approx

export function useOptionChain() {
  const [chainData, setChainData] = useState<OptionChainData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const { fetchOptionChain } = useOpenAlgoREST();
  const underlying = useTradingStore((s) => s.underlying);
  const expiry = useTradingStore((s) => s.expiry);
  const spotPrice = useTradingStore((s) => s.spotPrice);
  const showOptionChain = useSettingsStore((s) => s.showOptionChain);

  const fetchChain = useCallback(async () => {
    if (!underlying || !expiry) return;

    setLoading(true);
    setError(null);

    try {
      const exchange = underlying === "SENSEX" || underlying === "BANKEX" ? "BFO" : "NFO";
      const resp = await fetchOptionChain(underlying, exchange, expiry);

      if (resp.status !== "success" || !resp.data) {
        setError("Failed to fetch option chain");
        return;
      }

      // Parse the response data into our OptionChainData structure
      const rawData = resp.data as Record<string, unknown>;
      const rawStrikes = (rawData.strikes ?? rawData.data ?? []) as Array<Record<string, unknown>>;

      const atmStrike = roundToStrike(spotPrice || 0, underlying);

      // Calculate expiry date for Greeks
      const expiryMatch = expiry.match(/^(\d{2})([A-Z]{3})(\d{2})$/);
      let expiryDate = new Date();
      if (expiryMatch) {
        const months: Record<string, number> = {
          JAN: 0, FEB: 1, MAR: 2, APR: 3, MAY: 4, JUN: 5,
          JUL: 6, AUG: 7, SEP: 8, OCT: 9, NOV: 10, DEC: 11,
        };
        const day = Number(expiryMatch[1]);
        const month = months[expiryMatch[2]!] ?? 0;
        const year = 2000 + Number(expiryMatch[3]);
        expiryDate = new Date(year, month, day, 15, 30); // 3:30 PM IST expiry
      }
      const tte = timeToExpiry(expiryDate);

      let totalCeOi = 0;
      let totalPeOi = 0;

      const strikes: OptionStrike[] = rawStrikes.map((s) => {
        const strike = Number(s.strike ?? s.strike_price ?? 0);
        const ceLtp = Number(s.ce_ltp ?? s.CE_LTP ?? 0);
        const peLtp = Number(s.pe_ltp ?? s.PE_LTP ?? 0);
        const ceOi = Number(s.ce_oi ?? s.CE_OI ?? 0);
        const peOi = Number(s.pe_oi ?? s.PE_OI ?? 0);

        totalCeOi += ceOi;
        totalPeOi += peOi;

        // Calculate IV from market prices
        const spot = spotPrice || atmStrike;
        const ceIv = ceLtp > 0 ? approximateIV(ceLtp, spot, strike, tte, RISK_FREE_RATE, "CE") : 0;
        const peIv = peLtp > 0 ? approximateIV(peLtp, spot, strike, tte, RISK_FREE_RATE, "PE") : 0;

        // Calculate Greeks
        const ceGreeks = calculateGreeks({ spot, strike, tte, rate: RISK_FREE_RATE, iv: ceIv || 0.2, optionType: "CE" });
        const peGreeks = calculateGreeks({ spot, strike, tte, rate: RISK_FREE_RATE, iv: peIv || 0.2, optionType: "PE" });

        return {
          strike,
          ceSymbol: String(s.ce_symbol ?? s.CE_symbol ?? ""),
          peSymbol: String(s.pe_symbol ?? s.PE_symbol ?? ""),
          ceLtp,
          peLtp,
          ceOi,
          peOi,
          ceOiChange: Number(s.ce_oi_change ?? s.CE_OI_change ?? 0),
          peOiChange: Number(s.pe_oi_change ?? s.PE_OI_change ?? 0),
          ceVolume: Number(s.ce_volume ?? s.CE_volume ?? 0),
          peVolume: Number(s.pe_volume ?? s.PE_volume ?? 0),
          ceIv,
          peIv,
          ceDelta: ceGreeks.delta,
          ceGamma: ceGreeks.gamma,
          ceTheta: ceGreeks.theta,
          ceVega: ceGreeks.vega,
          peDelta: peGreeks.delta,
          peGamma: peGreeks.gamma,
          peTheta: peGreeks.theta,
          peVega: peGreeks.vega,
        };
      });

      const pcr = totalCeOi > 0 ? totalPeOi / totalCeOi : 0;

      setChainData({
        underlying,
        spotPrice: spotPrice || atmStrike,
        expiry,
        strikes,
        atmStrike,
        totalCeOi,
        totalPeOi,
        pcr,
        timestamp: Date.now(),
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Option chain fetch failed");
    } finally {
      setLoading(false);
    }
  }, [underlying, expiry, spotPrice, fetchOptionChain]);

  // Start/stop polling based on whether OC panel is visible
  useEffect(() => {
    if (showOptionChain) {
      fetchChain(); // Immediate fetch
      intervalRef.current = setInterval(fetchChain, CONFIG.POLL_OPTION_CHAIN);
    }

    return () => {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
        intervalRef.current = null;
      }
    };
  }, [showOptionChain, fetchChain]);

  return {
    chainData,
    loading,
    error,
    refresh: fetchChain,
  };
}
