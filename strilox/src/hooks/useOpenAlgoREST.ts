/**
 * REST API wrapper for OpenAlgo.
 * Every request body includes {"apikey": "..."}.
 * All orders use the "Strilox" strategy tag.
 */

import { useCallback } from "react";
import ky from "ky";
import { CONFIG } from "../config";
import type {
  SmartOrderRequest,
  SmartOrderResponse,
  ModifyOrderRequest,
  ModifyOrderResponse,
  CancelOrderRequest,
  CancelAllOrderRequest,
  CancelOrderResponse,
  ClosePositionRequest,
  ClosePositionResponse,
  QuoteRequest,
  QuoteResponse,
  DepthRequest,
  DepthResponse,
  HistoryRequest,
  HistoryResponse,
  OptionChainRequest,
  OptionSymbolRequest,
  OptionSymbolResponse,
  FundsResponse,
} from "../types/openalgo";
import type { Order, Position, Trade, Funds, ProductType, OrderAction, OrderPriceType } from "../types/order";
import type { OHLCV } from "../types/market";

const api = ky.create({
  prefixUrl: `${CONFIG.OPENALGO_URL}/api/v1`,
  timeout: 10000,
  retry: { limit: 1, statusCodes: [408, 500, 502, 503, 504] },
  headers: {
    "Content-Type": "application/json",
  },
});

function apikey(): string {
  return CONFIG.OPENALGO_API_KEY;
}

export function useOpenAlgoREST() {
  // ─── Order Placement ─────────────────────────────────────────────────

  const placeSmartOrder = useCallback(
    async (params: {
      symbol: string;
      action: OrderAction;
      exchange: string;
      priceType: OrderPriceType;
      product: ProductType;
      quantity: number;
      positionSize: number;
      price?: number;
      triggerPrice?: number;
    }): Promise<SmartOrderResponse> => {
      const body: SmartOrderRequest = {
        apikey: apikey(),
        strategy: CONFIG.STRATEGY_TAG,
        symbol: params.symbol,
        action: params.action,
        exchange: params.exchange,
        pricetype: params.priceType,
        product: params.product,
        quantity: String(params.quantity),
        position_size: String(params.positionSize),
        ...(params.price != null ? { price: String(params.price) } : {}),
        ...(params.triggerPrice != null ? { trigger_price: String(params.triggerPrice) } : {}),
      };

      return api.post("placesmartorder", { json: body }).json<SmartOrderResponse>();
    },
    [],
  );

  // ─── Order Modification ──────────────────────────────────────────────

  const modifyOrder = useCallback(
    async (params: {
      orderId: string;
      symbol: string;
      action: OrderAction;
      exchange: string;
      priceType: OrderPriceType;
      product: ProductType;
      quantity: number;
      price?: number;
      triggerPrice?: number;
    }): Promise<ModifyOrderResponse> => {
      const body: ModifyOrderRequest = {
        apikey: apikey(),
        strategy: CONFIG.STRATEGY_TAG,
        orderid: params.orderId,
        symbol: params.symbol,
        action: params.action,
        exchange: params.exchange,
        pricetype: params.priceType,
        product: params.product,
        quantity: String(params.quantity),
        ...(params.price != null ? { price: String(params.price) } : {}),
        ...(params.triggerPrice != null ? { trigger_price: String(params.triggerPrice) } : {}),
      };

      return api.post("modifyorder", { json: body }).json<ModifyOrderResponse>();
    },
    [],
  );

  // ─── Order Cancellation ──────────────────────────────────────────────

  const cancelOrder = useCallback(async (orderId: string): Promise<CancelOrderResponse> => {
    const body: CancelOrderRequest = {
      apikey: apikey(),
      strategy: CONFIG.STRATEGY_TAG,
      orderid: orderId,
    };
    return api.post("cancelorder", { json: body }).json<CancelOrderResponse>();
  }, []);

  const cancelAllOrders = useCallback(async (): Promise<CancelOrderResponse> => {
    const body: CancelAllOrderRequest = {
      apikey: apikey(),
      strategy: CONFIG.STRATEGY_TAG,
    };
    return api.post("cancelallorder", { json: body }).json<CancelOrderResponse>();
  }, []);

  // ─── Close Position ──────────────────────────────────────────────────

  const closePosition = useCallback(
    async (symbol: string, exchange: string, product: ProductType): Promise<ClosePositionResponse> => {
      const body: ClosePositionRequest = {
        apikey: apikey(),
        strategy: CONFIG.STRATEGY_TAG,
        symbol,
        exchange,
        product,
      };
      return api.post("closeposition", { json: body }).json<ClosePositionResponse>();
    },
    [],
  );

  // ─── Position Book ───────────────────────────────────────────────────

  const fetchPositions = useCallback(async (): Promise<Position[]> => {
    const body = { apikey: apikey(), strategy: CONFIG.STRATEGY_TAG };
    const resp = await api.post("positionbook", { json: body }).json<{
      status: string;
      data?: Array<Record<string, unknown>>;
    }>();

    if (resp.status !== "success" || !resp.data) return [];

    return resp.data.map((p) => ({
      symbol: String(p.symbol ?? ""),
      exchange: String(p.exchange ?? ""),
      product: String(p.product ?? "MIS") as ProductType,
      quantity: Number(p.quantity ?? 0),
      averagePrice: Number(p.average_price ?? p.averageprice ?? 0),
      ltp: Number(p.ltp ?? 0),
      pnl: Number(p.pnl ?? p.realised ?? 0),
      unrealizedPnl: Number(p.unrealised ?? p.unrealizedpnl ?? 0),
      buyQuantity: Number(p.buy_quantity ?? p.buyqty ?? 0),
      sellQuantity: Number(p.sell_quantity ?? p.sellqty ?? 0),
      buyValue: Number(p.buy_value ?? 0),
      sellValue: Number(p.sell_value ?? 0),
    }));
  }, []);

  // ─── Order Book ──────────────────────────────────────────────────────

  const fetchOrders = useCallback(async (): Promise<Order[]> => {
    const body = { apikey: apikey(), strategy: CONFIG.STRATEGY_TAG };
    const resp = await api.post("orderbook", { json: body }).json<{
      status: string;
      data?: Array<Record<string, unknown>>;
    }>();

    if (resp.status !== "success" || !resp.data) return [];

    return resp.data.map((o) => ({
      orderId: String(o.orderid ?? o.order_id ?? ""),
      symbol: String(o.symbol ?? ""),
      exchange: String(o.exchange ?? ""),
      action: String(o.action ?? o.transaction_type ?? "BUY") as OrderAction,
      quantity: Number(o.quantity ?? 0),
      price: Number(o.price ?? 0),
      triggerPrice: Number(o.trigger_price ?? o.triggerprice ?? 0),
      priceType: String(o.pricetype ?? o.order_type ?? "MARKET") as OrderPriceType,
      product: String(o.product ?? "MIS") as ProductType,
      status: String(o.status ?? "PENDING") as Order["status"],
      filledQuantity: Number(o.filled_quantity ?? o.filledqty ?? 0),
      averagePrice: Number(o.average_price ?? o.averageprice ?? 0),
      timestamp: String(o.timestamp ?? o.order_timestamp ?? ""),
      strategy: String(o.strategy ?? o.tag ?? ""),
      rejectionReason: o.rejection_reason ? String(o.rejection_reason) : undefined,
    }));
  }, []);

  // ─── Trade Book ──────────────────────────────────────────────────────

  const fetchTrades = useCallback(async (): Promise<Trade[]> => {
    const body = { apikey: apikey(), strategy: CONFIG.STRATEGY_TAG };
    const resp = await api.post("tradebook", { json: body }).json<{
      status: string;
      data?: Array<Record<string, unknown>>;
    }>();

    if (resp.status !== "success" || !resp.data) return [];

    return resp.data.map((t) => ({
      tradeId: String(t.tradeid ?? t.trade_id ?? ""),
      orderId: String(t.orderid ?? t.order_id ?? ""),
      symbol: String(t.symbol ?? ""),
      exchange: String(t.exchange ?? ""),
      action: String(t.action ?? t.transaction_type ?? "BUY") as OrderAction,
      quantity: Number(t.quantity ?? 0),
      price: Number(t.price ?? 0),
      product: String(t.product ?? "MIS") as ProductType,
      timestamp: String(t.timestamp ?? t.fill_timestamp ?? ""),
    }));
  }, []);

  // ─── Funds ───────────────────────────────────────────────────────────

  const fetchFunds = useCallback(async (): Promise<Funds> => {
    const body = { apikey: apikey() };
    const resp = await api.post("funds", { json: body }).json<{
      status: string;
      data?: Record<string, number>;
    }>();

    // OpenAlgo wraps funds inside a "data" field
    const d = resp.data ?? {};

    return {
      availableCash: d.availablecash ?? 0,
      collateral: d.collateral ?? 0,
      m2mUnrealized: d.m2munrealized ?? 0,
      m2mRealized: d.m2mrealized ?? 0,
      utilisedDebits: d.utiliseddebits ?? 0,
      totalMargin: (d.availablecash ?? 0) + (d.collateral ?? 0),
      usedMargin: d.utiliseddebits ?? 0,
    };
  }, []);

  // ─── Quotes ──────────────────────────────────────────────────────────

  const fetchQuote = useCallback(async (symbol: string, exchange: string): Promise<QuoteResponse> => {
    const body: QuoteRequest = { apikey: apikey(), symbol, exchange };
    return api.post("quotes", { json: body }).json<QuoteResponse>();
  }, []);

  // ─── Depth ───────────────────────────────────────────────────────────

  const fetchDepth = useCallback(async (symbol: string, exchange: string): Promise<DepthResponse> => {
    const body: DepthRequest = { apikey: apikey(), symbol, exchange };
    return api.post("depth", { json: body }).json<DepthResponse>();
  }, []);

  // ─── History ─────────────────────────────────────────────────────────

  const fetchHistory = useCallback(
    async (
      symbol: string,
      exchange: string,
      interval: HistoryRequest["interval"],
      startDate?: string,
      endDate?: string,
    ): Promise<OHLCV[]> => {
      // Default to last 5 trading days if no dates provided
      if (!endDate) {
        const now = new Date();
        endDate = now.toISOString().slice(0, 10);
      }
      if (!startDate) {
        const start = new Date();
        start.setDate(start.getDate() - 5);
        startDate = start.toISOString().slice(0, 10);
      }

      const body: HistoryRequest = {
        apikey: apikey(),
        symbol,
        exchange,
        interval,
        start_date: startDate,
        end_date: endDate,
      };
      const resp = await api.post("history", { json: body }).json<HistoryResponse>();

      if (resp.status !== "success" || !resp.data) return [];

      return resp.data.map((bar) => ({
        time: bar.timestamp,
        open: bar.open,
        high: bar.high,
        low: bar.low,
        close: bar.close,
        volume: bar.volume,
      }));
    },
    [],
  );

  // ─── Option Chain ────────────────────────────────────────────────────

  const fetchOptionChain = useCallback(
    async (symbol: string, exchange: string, expiry?: string) => {
      const body: OptionChainRequest = {
        apikey: apikey(),
        symbol,
        exchange,
        ...(expiry ? { expiry } : {}),
      };
      return api.post("optionchain", { json: body }).json<{
        status: string;
        data?: unknown;
      }>();
    },
    [],
  );

  // ─── Option Symbol ───────────────────────────────────────────────────

  const fetchOptionSymbol = useCallback(
    async (
      symbol: string,
      exchange: string,
      expiry: string,
      strike: number,
      optionType: "CE" | "PE",
    ): Promise<string | null> => {
      const body: OptionSymbolRequest = {
        apikey: apikey(),
        symbol,
        exchange,
        expiry,
        strike,
        option_type: optionType,
      };
      const resp = await api.post("optionsymbol", { json: body }).json<OptionSymbolResponse>();
      return resp.symbol ?? null;
    },
    [],
  );

  return {
    placeSmartOrder,
    modifyOrder,
    cancelOrder,
    cancelAllOrders,
    closePosition,
    fetchPositions,
    fetchOrders,
    fetchTrades,
    fetchFunds,
    fetchQuote,
    fetchDepth,
    fetchHistory,
    fetchOptionChain,
    fetchOptionSymbol,
  };
}
