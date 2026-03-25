import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api-client";
import type { Quote, OHLCV } from "@/lib/types";

/**
 * Fetch a single quote for a symbol.
 * Stale after 30s (markets move, but we have WS for live).
 */
export function useQuote(symbol: string, exchange = "NSE") {
  return useQuery({
    queryKey: ["quote", symbol, exchange],
    queryFn: () =>
      api.get<Quote>(`/market/quote/${symbol}?exchange=${exchange}`),
    enabled: !!symbol,
    staleTime: 30_000,
    refetchInterval: 30_000, // Poll every 30s as WS backup
  });
}

/**
 * Fetch OHLCV candle history for chart rendering.
 * Only refetches when symbol/interval changes.
 */
export function useHistory(
  symbol: string,
  interval = "5m",
  exchange = "NSE"
) {
  return useQuery({
    queryKey: ["history", symbol, interval, exchange],
    queryFn: async () => {
      const res = await api.get<{ candles: OHLCV[] }>(
        `/market/history/${symbol}?interval=${interval}&exchange=${exchange}`
      );
      return res.candles;
    },
    enabled: !!symbol,
    staleTime: 60_000,
  });
}

/**
 * Fetch broker connection status.
 * Used by the header to show green/yellow/red indicator.
 */
export function useBrokerStatus() {
  return useQuery({
    queryKey: ["broker-status"],
    queryFn: () =>
      api.get<{ circuit_state: string; healthy: boolean; degraded: boolean }>(
        "/market/broker-status"
      ),
    staleTime: 10_000,
    refetchInterval: 10_000,
  });
}
