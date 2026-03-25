/**
 * Chat message bubble — renders user or AI messages with cosmic styling.
 *
 * User messages: right-aligned, subtle stardust background
 * AI messages: left-aligned, cosmic-card with aurora border glow that pulses while streaming
 * Tool results: rendered inline via ToolRenderer
 * Trust metadata: confidence meter, model badge, reasoning chain for AI messages
 *
 * Spec ref: Section 4 (AI Chat Bubbles), Section 5 (Chat), Section 5 (Trust & Transparency)
 */
import { motion } from "motion/react";
import { Bot, User } from "lucide-react";
import type { UIMessage } from "ai";
import { cn } from "@/lib/cn";
import { ToolRenderer } from "./tool-renderer";
import { ConfidenceMeter } from "./confidence-meter";
import { ReasoningChain } from "./reasoning-chain";
import { ModelBadge } from "./model-picker";
import type { ToolResult } from "@/hooks/use-chat";

export interface MessageMetadata {
  provider?: string;
  confidence?: number;
  reasoning?: string;
  latencyMs?: number;
  inputTokens?: number;
  outputTokens?: number;
}

interface MessageBubbleProps {
  message: UIMessage;
  isStreaming?: boolean;
  toolResults?: ToolResult[];
  metadata?: MessageMetadata;
  onToolConfirm?: (toolResult: ToolResult) => void;
  onToolReject?: (toolResult: ToolResult) => void;
}

/** Extract concatenated text from UIMessage parts */
function getMessageText(message: UIMessage): string {
  return message.parts
    .filter((p): p is { type: "text"; text: string } => p.type === "text")
    .map((p) => p.text)
    .join("");
}

export function MessageBubble({
  message,
  isStreaming = false,
  toolResults,
  metadata,
  onToolConfirm,
  onToolReject,
}: MessageBubbleProps) {
  const isUser = message.role === "user";
  const text = getMessageText(message);

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2, ease: "easeOut" }}
      className={cn(
        "flex gap-3 max-w-[85%]",
        isUser ? "ml-auto flex-row-reverse" : "mr-auto",
      )}
    >
      {/* Avatar */}
      <div
        className={cn(
          "shrink-0 w-8 h-8 rounded-lg flex items-center justify-center mt-1",
          isUser
            ? "bg-stardust border border-cosmic-border"
            : "bg-linear-to-br from-nova-cyan to-nova-purple",
        )}
      >
        {isUser ? (
          <User size={16} className="text-moonlight" />
        ) : (
          <Bot size={16} className="text-void" />
        )}
      </div>

      {/* Message content */}
      <div className="flex flex-col gap-1 min-w-0 flex-1">
        <div
          className={cn(
            "rounded-xl px-4 py-3 text-[15px] leading-[1.7]",
            isUser
              ? "bg-stardust border border-cosmic-border text-star-white"
              : cn(
                  "cosmic-card text-star-white transition-all duration-300",
                  isStreaming && "ai-glow border-nova-purple/20",
                ),
          )}
        >
          {/* Text content */}
          {text && (
            <div className="prose-custom whitespace-pre-wrap wrap-break-word">
              {text}
              {/* Streaming cursor */}
              {isStreaming && (
                <motion.span
                  className="inline-block w-0.5 h-[1em] bg-nova-cyan ml-0.5 align-middle"
                  animate={{ opacity: [1, 0, 1] }}
                  transition={{ duration: 0.8, repeat: Infinity }}
                />
              )}
            </div>
          )}

          {/* Tool results rendered inline */}
          {toolResults && toolResults.length > 0 && (
            <div className="mt-2 space-y-2">
              {toolResults.map((tr) => (
                <ToolRenderer
                  key={tr.toolCallId}
                  toolResult={tr}
                  onConfirm={onToolConfirm}
                  onReject={onToolReject}
                />
              ))}
            </div>
          )}

          {/* Trust metadata footer — AI messages only, not while streaming */}
          {!isUser && metadata && !isStreaming && (
            <div className="mt-3 pt-2 border-t border-cosmic-border/40 flex flex-wrap items-center gap-3">
              {metadata.provider && <ModelBadge provider={metadata.provider} />}
              {metadata.confidence != null && metadata.confidence > 0 && (
                <ConfidenceMeter confidence={metadata.confidence} compact />
              )}
              {metadata.latencyMs != null && metadata.latencyMs > 0 && (
                <span className="text-xs font-mono text-dim">
                  {metadata.latencyMs}ms
                </span>
              )}
              {metadata.outputTokens != null && metadata.outputTokens > 0 && (
                <span className="text-xs font-mono text-dim">
                  {metadata.outputTokens} tok
                </span>
              )}
              {metadata.reasoning && (
                <ReasoningChain reasoning={metadata.reasoning} />
              )}
            </div>
          )}
        </div>
      </div>
    </motion.div>
  );
}
