import { createFileRoute } from "@tanstack/react-router";
import { MessageSquare } from "lucide-react";

export const Route = createFileRoute("/chat")({
  component: ChatPage,
});

const SUGGESTED_PROMPTS = [
  "Show NIFTY chart",
  "My current positions",
  "Market regime today",
  "Run a NIFTY straddle backtest",
  "IV rank for NIFTY",
  "Place a paper trade",
] as const;

function ChatPage() {
  return (
    <div className="max-w-4xl mx-auto">
      {/* Welcome card */}
      <div className="cosmic-card p-8 text-center">
        <div className="w-14 h-14 mx-auto rounded-2xl bg-linear-to-br from-nova-cyan to-nova-purple flex items-center justify-center text-void ai-glow-pulse mb-5">
          <MessageSquare size={26} className="text-void" />
        </div>
        <h1 className="text-3xl font-bold bg-linear-to-r from-nova-cyan via-nova-purple to-nova-blue bg-clip-text text-transparent">
          KalamIQ Nova
        </h1>
        <p className="mt-3 text-moonlight text-lg">
          What would you like to trade today?
        </p>
        <p className="mt-1 text-dim text-sm">
          Ask me anything — charts, positions, strategies, Greeks, backtests.
        </p>

        {/* Suggested prompts */}
        <div className="mt-7 flex gap-2.5 justify-center flex-wrap">
          {SUGGESTED_PROMPTS.map((prompt) => (
            <button
              key={prompt}
              className="px-4 py-2 rounded-lg border border-cosmic-border text-sm text-moonlight hover:text-star-white hover:border-nova-purple/30 hover:bg-stardust transition-all duration-150"
            >
              {prompt}
            </button>
          ))}
        </div>
      </div>

      {/* Placeholder chat area */}
      <div className="mt-6 cosmic-card p-6 min-h-[200px] flex items-center justify-center">
        <p className="text-dim text-sm">
          AI chat interface — coming in Phase 2
        </p>
      </div>
    </div>
  );
}
