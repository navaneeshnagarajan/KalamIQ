import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api-client";
import type { Position, Order, Fund } from "@/lib/types";

/**
 * Fetch current open positions.
 * Refetches every 5s during market hours for near-real-time P&L.
 */
export function usePositions() {
  return useQuery({
    queryKey: ["positions"],
    queryFn: async () => {
      const res = await api.get<{ positions: Position[] }>("/trading/positions");
      return res.positions;
    },
    staleTime: 5_000,
    refetchInterval: 5_000,
  });
}

/**
 * Fetch order book.
 */
export function useOrders() {
  return useQuery({
    queryKey: ["orders"],
    queryFn: async () => {
      const res = await api.get<{ orders: Order[] }>("/trading/orders");
      return res.orders;
    },
    staleTime: 5_000,
    refetchInterval: 10_000,
  });
}

/**
 * Fetch funds/margin info.
 */
export function useFunds() {
  return useQuery({
    queryKey: ["funds"],
    queryFn: () => api.get<Fund>("/trading/funds"),
    staleTime: 10_000,
    refetchInterval: 15_000,
  });
}

/**
 * Place an order mutation.
 * Invalidates positions + orders queries on success.
 */
export function usePlaceOrder() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (order: {
      symbol: string;
      exchange?: string;
      side: string;
      quantity: number;
      orderType?: string;
      productType?: string;
      price?: number;
      triggerPrice?: number;
      idempotencyKey: string;
    }) =>
      api.post("/trading/order", {
        symbol: order.symbol,
        exchange: order.exchange ?? "NSE",
        side: order.side,
        quantity: order.quantity,
        order_type: order.orderType ?? "MARKET",
        product_type: order.productType ?? "MIS",
        price: order.price ?? 0,
        trigger_price: order.triggerPrice ?? 0,
        idempotency_key: order.idempotencyKey,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["positions"] });
      queryClient.invalidateQueries({ queryKey: ["orders"] });
      queryClient.invalidateQueries({ queryKey: ["funds"] });
    },
  });
}

/**
 * Close a specific position.
 */
export function useClosePosition() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (req: {
      symbol: string;
      exchange?: string;
      productType?: string;
      idempotencyKey: string;
    }) =>
      api.post("/trading/close-position", {
        symbol: req.symbol,
        exchange: req.exchange ?? "NSE",
        product_type: req.productType ?? "MIS",
        idempotency_key: req.idempotencyKey,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["positions"] });
      queryClient.invalidateQueries({ queryKey: ["funds"] });
    },
  });
}

/**
 * Kill switch mutation.
 */
export function useKillSwitch() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (idempotencyKey: string) =>
      api.post("/trading/kill-switch", {
        confirm: true,
        idempotency_key: idempotencyKey,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["positions"] });
      queryClient.invalidateQueries({ queryKey: ["orders"] });
      queryClient.invalidateQueries({ queryKey: ["funds"] });
    },
  });
}
