/**
 * Main chat interface container.
 *
 * Layout: messages list (scrollable) + input bar (fixed bottom).
 * Shows suggested prompts when conversation is empty.
 * Integrates: MessageBubble, ThinkingIndicator, ToolRenderer, ModelPicker.
 *
 * Spec ref: Section 6.2 (Chat page)
 */
import { useRef, useEffect, useCallback } from "react";
import { Send, Square, MessageSquare } from "lucide-react";
import { AnimatePresence } from "motion/react";
import { useKalamIQChat } from "@/hooks/use-chat";
import { useChatStore } from "@/stores/chat-store";
import { MessageBubble } from "./message-bubble";
import { ThinkingIndicator } from "./thinking-indicator";
import { ModelPicker } from "./model-picker";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/cn";

const SUGGESTED_PROMPTS = [
  "Show me NIFTY chart",
  "What are my positions?",
  "Market regime today",
  "Run a NIFTY straddle backtest",
  "IV rank for NIFTY",
  "Place a paper trade",
] as const;

export function ChatInterface() {
  const {
    messages,
    isLoading,
    input,
    handleSubmit,
    handleInputChange,
    sendMessage,
    stop,
    toolResults,
  } = useKalamIQChat();

  const { isThinking, lastMetadata } = useChatStore();
  const scrollRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  // Auto-scroll to bottom on new messages or thinking state change
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, isThinking]);

  // Focus input on mount
  useEffect(() => {
    inputRef.current?.focus();
  }, []);

  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        if (input.trim() && !isLoading) {
          handleSubmit(e as unknown as React.FormEvent);
        }
      }
    },
    [input, isLoading, handleSubmit],
  );

  const isEmpty = messages.length === 0;
  const lastMessageId = messages[messages.length - 1]?.id;

  return (
    <div className="flex flex-col h-full max-w-4xl mx-auto w-full">
      {/* Messages area */}
      <div
        ref={scrollRef}
        className="flex-1 overflow-y-auto px-4 py-6 space-y-4 scroll-smooth"
        role="log"
        aria-live="polite"
      >
        {isEmpty ? (
          /* Welcome screen */
          <div className="flex flex-col items-center justify-center min-h-[60vh]">
            <div className="text-center max-w-lg">
              {/* Icon */}
              <div className="w-14 h-14 mx-auto rounded-2xl bg-linear-to-br from-nova-cyan to-nova-purple flex items-center justify-center ai-glow-pulse mb-5">
                <MessageSquare size={26} className="text-void" />
              </div>

              {/* Heading */}
              <h1 className="text-3xl font-bold bg-linear-to-r from-nova-cyan via-nova-purple to-nova-blue bg-clip-text text-transparent">
                KalamIQ Nova
              </h1>
              <p className="mt-3 text-moonlight text-lg">
                What would you like to trade today?
              </p>
              <p className="mt-1 text-dim text-sm">
                Ask me anything — charts, positions, strategies, Greeks,
                backtests.
              </p>

              {/* Suggested prompts */}
              <div className="mt-7 flex gap-2.5 justify-center flex-wrap">
                {SUGGESTED_PROMPTS.map((prompt) => (
                  <button
                    key={prompt}
                    onClick={() => sendMessage(prompt)}
                    className="px-4 py-2 rounded-lg border border-cosmic-border text-sm text-moonlight hover:text-star-white hover:border-nova-purple/30 hover:bg-stardust transition-all duration-150 cursor-pointer"
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          </div>
        ) : (
          /* Message list */
          messages.map((message) => {
            const isLastMessage = message.id === lastMessageId;
            const isStreamingThis =
              isLoading && isLastMessage && message.role === "assistant";

            // Attach tool results to the last assistant message
            const messageToolResults =
              isLastMessage && message.role === "assistant"
                ? toolResults
                : undefined;

            // Attach metadata to last assistant message when done
            const messageMetadata =
              isLastMessage && message.role === "assistant" && !isLoading
                ? {
                    provider: lastMetadata?.provider,
                    latencyMs: lastMetadata?.latencyMs,
                    outputTokens: lastMetadata?.outputTokens,
                  }
                : undefined;

            return (
              <MessageBubble
                key={message.id}
                message={message}
                isStreaming={isStreamingThis}
                toolResults={messageToolResults}
                metadata={messageMetadata}
              />
            );
          })
        )}

        {/* Thinking indicator — shown while waiting for first token */}
        <AnimatePresence>
          {isThinking && messages[messages.length - 1]?.role === "user" && (
            <ThinkingIndicator />
          )}
        </AnimatePresence>
      </div>

      {/* Input bar */}
      <div className="border-t border-cosmic-border bg-nebula/60 backdrop-blur-sm">
        {/* Model picker row */}
        <div className="flex items-center justify-between px-4 pt-2 pb-1">
          <ModelPicker />
          {lastMetadata && (
            <span className="text-xs text-dim font-mono">
              {lastMetadata.outputTokens > 0
                ? `${lastMetadata.outputTokens} tok · `
                : ""}
              {lastMetadata.latencyMs > 0 ? `${lastMetadata.latencyMs}ms` : ""}
            </span>
          )}
        </div>

        {/* Input + send */}
        <form
          onSubmit={handleSubmit}
          className="flex items-end gap-3 px-4 pb-4"
        >
          <textarea
            ref={inputRef}
            value={input}
            onChange={handleInputChange}
            onKeyDown={handleKeyDown}
            placeholder="Ask anything about markets, positions, strategies..."
            aria-label="Chat message"
            rows={1}
            className={cn(
              "flex-1 resize-none bg-stardust border border-cosmic-border rounded-xl px-4 py-3",
              "text-star-white placeholder:text-dim text-[15px] leading-relaxed",
              "focus:outline-none focus:border-nova-purple/30 focus:ring-1 focus:ring-nova-purple/20",
              "transition-all duration-150 min-h-[48px] max-h-[200px]",
            )}
            style={{
              // Auto-grow textarea
              height: "auto",
              overflowY: input.split("\n").length > 5 ? "auto" : "hidden",
            }}
            onInput={(e) => {
              const target = e.target as HTMLTextAreaElement;
              target.style.height = "auto";
              target.style.height = `${Math.min(target.scrollHeight, 200)}px`;
            }}
          />

          {isLoading ? (
            <Button
              type="button"
              onClick={stop}
              variant="ghost"
              size="icon"
              aria-label="Stop AI response"
              className="rounded-xl h-11 w-11 shrink-0 text-loss hover:text-loss/80 hover:bg-loss/10"
            >
              <Square size={18} />
            </Button>
          ) : (
            <Button
              type="submit"
              disabled={!input.trim()}
              variant="ghost"
              size="icon"
              aria-label="Send message"
              className="rounded-xl h-11 w-11 shrink-0 text-nova-cyan hover:text-nova-cyan/80 hover:bg-nova-cyan/10 disabled:text-dim disabled:opacity-50"
            >
              <Send size={18} />
            </Button>
          )}
        </form>
      </div>
    </div>
  );
}
