/**
 * Tool Renderer — maps AI tool call results to live React components.
 *
 * When the AI calls a tool (e.g., get_chart), the backend returns:
 * { component: "TradingChart", result: { symbol: "NIFTY", ... } }
 *
 * This component renders the actual React component inline in the chat.
 * Charts stay live (WebSocket-connected) — they're not static images.
 *
 * Spec ref: Section 5 (Tool Rendering)
 */
import { lazy, Suspense } from "react";
import type { ToolResult } from "../../hooks/use-chat";

// Lazy-load heavy components to keep initial chat bundle small
const TradingChart = lazy(() =>
  import("../charts/trading-chart").then((m) => ({ default: m.TradingChart })),
);
const PositionTable = lazy(() =>
  import("../trading/position-table").then((m) => ({
    default: m.PositionTable,
  })),
);
const OrderBook = lazy(() =>
  import("../trading/order-book").then((m) => ({ default: m.OrderBook })),
);
const FundsBar = lazy(() =>
  import("../trading/funds-bar").then((m) => ({ default: m.FundsBar })),
);
const Watchlist = lazy(() =>
  import("../trading/watchlist").then((m) => ({ default: m.Watchlist })),
);

// Component registry — maps backend component names to React components
const COMPONENT_REGISTRY: Record<
  string,
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  React.LazyExoticComponent<React.ComponentType<any>> | React.ComponentType<any>
> = {
  TradingChart,
  PositionTable,
  OrderBook,
  FundsBar,
  Watchlist,
  // Placeholder for Phase 4+ features:
  // OptionChain, PortfolioGreeks, IVSurface, ScreenerGrid, PayoffDiagram, RegimeGauge
};

interface ToolRendererProps {
  toolResult: ToolResult;
  onConfirm?: (toolResult: ToolResult) => void;
  onReject?: (toolResult: ToolResult) => void;
}

export function ToolRenderer({
  toolResult,
  onConfirm,
  onReject,
}: ToolRendererProps) {
  const { component, result, requiresConfirmation, toolName } = toolResult;

  // Trade confirmation card
  if (requiresConfirmation) {
    const TradeConfirmation = lazy(() =>
      import("./trade-confirmation").then((m) => ({
        default: m.TradeConfirmation,
      })),
    );
    return (
      <Suspense fallback={<ToolSkeleton />}>
        <TradeConfirmation
          toolResult={toolResult}
          onConfirm={() => onConfirm?.(toolResult)}
          onReject={() => onReject?.(toolResult)}
        />
      </Suspense>
    );
  }

  // No component mapping — render raw data as formatted JSON
  if (!component || !COMPONENT_REGISTRY[component]) {
    return <RawToolResult toolName={toolName} result={result} />;
  }

  const Component = COMPONENT_REGISTRY[component];
  const props = (result.data || result) as Record<string, unknown>;

  return (
    <div className="mt-3 rounded-lg border border-cosmic-border overflow-hidden">
      <Suspense fallback={<ToolSkeleton />}>
        <Component {...props} />
      </Suspense>
    </div>
  );
}

function ToolSkeleton() {
  return (
    <div className="h-48 rounded-lg bg-stardust animate-pulse flex items-center justify-center">
      <span className="text-dim text-sm">Loading component...</span>
    </div>
  );
}

function RawToolResult({
  toolName,
  result,
}: {
  toolName: string;
  result: Record<string, unknown>;
}) {
  const data = result.data || result;
  const message = (data as Record<string, unknown>).message;

  if (message && typeof message === "string") {
    return (
      <div className="mt-2 px-3 py-2 rounded-lg bg-stardust/50 border border-cosmic-border text-sm text-moonlight">
        {message}
      </div>
    );
  }

  return (
    <div className="mt-2 px-3 py-2 rounded-lg bg-stardust/50 border border-cosmic-border">
      <div className="text-xs text-dim mb-1 font-mono">{toolName}</div>
      <pre className="text-xs text-moonlight overflow-x-auto font-mono">
        {JSON.stringify(data, null, 2)}
      </pre>
    </div>
  );
}
