import { useState } from "react";
import { Plus, X, Star } from "lucide-react";
import { cn } from "@/lib/cn";
import { useTradingStore } from "@/stores/trading-store";
import { useSubscribe } from "@/hooks/use-websocket";
import { formatPrice, formatPercent, pnlColor } from "@/lib/format";
import { FO_INDICES } from "@/lib/constants";

export function Watchlist() {
  const {
    watchlist,
    activeSymbol,
    prices,
    setActiveSymbol,
    addToWatchlist,
    removeFromWatchlist,
  } = useTradingStore();
  const [showAdd, setShowAdd] = useState(false);
  const [searchInput, setSearchInput] = useState("");

  // Subscribe to all watchlist symbols via WebSocket
  useSubscribe(watchlist);

  const filteredSymbols = FO_INDICES.filter(
    (s) =>
      !watchlist.includes(s) &&
      s.toLowerCase().includes(searchInput.toLowerCase()),
  );

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="flex items-center justify-between px-3 py-2 border-b border-cosmic-border">
        <span className="text-xs font-semibold text-moonlight uppercase tracking-wider">
          Watchlist
        </span>
        <button
          onClick={() => setShowAdd(!showAdd)}
          className="p-1 rounded hover:bg-stardust text-moonlight hover:text-star-white transition-colors"
        >
          <Plus size={14} />
        </button>
      </div>

      {/* Add symbol search */}
      {showAdd && (
        <div className="px-3 py-2 border-b border-cosmic-border">
          <input
            type="text"
            placeholder="Search symbol..."
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            aria-label="Search symbol to add to watchlist"
            className="w-full px-2 py-1 text-xs bg-stardust border border-cosmic-border rounded text-star-white placeholder:text-dim focus:outline-none focus:border-nova-cyan/50"
            autoFocus
          />
          {searchInput && (
            <div className="mt-1 max-h-24 overflow-y-auto">
              {filteredSymbols.map((sym) => (
                <button
                  key={sym}
                  onClick={() => {
                    addToWatchlist(sym);
                    setSearchInput("");
                    setShowAdd(false);
                  }}
                  className="block w-full text-left px-2 py-1 text-xs text-moonlight hover:text-star-white hover:bg-stardust rounded"
                >
                  {sym}
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Symbol list */}
      <div className="flex-1 overflow-y-auto">
        {watchlist.map((symbol) => {
          const price = prices[symbol];
          const isActive = symbol === activeSymbol;
          return (
            <button
              key={symbol}
              onClick={() => setActiveSymbol(symbol)}
              className={cn(
                "w-full flex items-center justify-between px-3 py-2 text-xs transition-colors group",
                isActive
                  ? "bg-nova-cyan/5 border-l-2 border-nova-cyan"
                  : "hover:bg-stardust border-l-2 border-transparent",
              )}
            >
              <div className="flex items-center gap-2">
                <Star
                  size={12}
                  className={cn(
                    isActive ? "text-nova-cyan fill-nova-cyan" : "text-dim",
                  )}
                />
                <span className="font-medium text-star-white">{symbol}</span>
              </div>
              <div className="flex items-center gap-3">
                {price ? (
                  <>
                    <span className="font-mono text-star-white">
                      {formatPrice(price.ltp)}
                    </span>
                    <span
                      className={cn("font-mono", pnlColor(price.changePercent))}
                    >
                      {formatPercent(price.changePercent)}
                    </span>
                  </>
                ) : (
                  <span className="text-dim">--</span>
                )}
                <button
                  aria-label={`Remove ${symbol} from watchlist`}
                  onClick={(e) => {
                    e.stopPropagation();
                    removeFromWatchlist(symbol);
                  }}
                  className="opacity-0 group-hover:opacity-100 transition-all"
                >
                  <X size={12} className="text-dim hover:text-loss" />
                </button>
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
