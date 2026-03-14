/** Order, Position, and Trade types */

export type OrderAction = "BUY" | "SELL";
export type OrderPriceType = "MARKET" | "LIMIT" | "SL" | "SL-M";
export type ProductType = "MIS" | "NRML";
export type OrderStatus =
  | "PENDING"
  | "OPEN"
  | "COMPLETE"
  | "CANCELLED"
  | "REJECTED"
  | "TRIGGER_PENDING";

export interface Order {
  orderId: string;
  symbol: string;
  exchange: string;
  action: OrderAction;
  quantity: number;
  price: number;
  triggerPrice: number;
  priceType: OrderPriceType;
  product: ProductType;
  status: OrderStatus;
  filledQuantity: number;
  averagePrice: number;
  timestamp: string;
  strategy: string;
  rejectionReason?: string;
}

export interface Position {
  symbol: string;
  exchange: string;
  product: ProductType;
  quantity: number; // Positive = long, negative = short
  averagePrice: number;
  ltp: number;
  pnl: number; // Realized P&L
  unrealizedPnl: number; // MTM P&L
  buyQuantity: number;
  sellQuantity: number;
  buyValue: number;
  sellValue: number;
}

export interface Trade {
  tradeId: string;
  orderId: string;
  symbol: string;
  exchange: string;
  action: OrderAction;
  quantity: number;
  price: number;
  product: ProductType;
  timestamp: string;
}

export interface Funds {
  availableCash: number;
  collateral: number;
  m2mUnrealized: number;
  m2mRealized: number;
  utilisedDebits: number;
  totalMargin: number;
  usedMargin: number;
}

/** Order request ready for placement */
export interface OrderRequest {
  symbol: string;
  action: OrderAction;
  exchange: string;
  priceType: OrderPriceType;
  product: ProductType;
  quantity: number;
  positionSize: number;
  price?: number;
  triggerPrice?: number;
}
