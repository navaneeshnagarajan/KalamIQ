/**
 * KalamIQ useChat hook — wraps Vercel AI SDK v5's useChat.
 *
 * AI SDK v5 API changes:
 * - useChat returns { messages, sendMessage, stop, status, error, setMessages }
 * - status: 'submitted' | 'streaming' | 'ready' | 'error'
 * - sendMessage({ text }) instead of append({ role, content })
 * - No built-in input/handleSubmit — managed locally in the component
 * - UIMessage has .text field for content, .parts for rich content
 * - Transport config via DefaultChatTransport or ChatInit options
 *
 * Spec ref: Section 5 (Vercel AI SDK integration)
 */
import { useChat as useAIChat } from "@ai-sdk/react";
import { DefaultChatTransport } from "ai";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useChatStore } from "@/stores/chat-store";

export interface ToolResult {
  toolCallId: string;
  toolName: string;
  result: Record<string, unknown>;
  component?: string;
  requiresConfirmation?: boolean;
}

interface UseKalamIQChatOptions {
  sessionId?: string;
}

export function useKalamIQChat(options: UseKalamIQChatOptions = {}) {
  const { selectedProvider, setIsThinking, setLastMetadata, activeSessionId } =
    useChatStore();

  const sessionId = options.sessionId || activeSessionId;

  // Local input state — AI SDK v5 does not manage input
  const [input, setInput] = useState("");

  // Tool results accumulated from SSE data stream
  const toolResultsRef = useRef<ToolResult[]>([]);
  const [toolResultsVersion, setToolResultsVersion] = useState(0);

  // Transport — recreated only when provider/session changes
  const transport = useMemo(
    () =>
      new DefaultChatTransport({
        api: "/api/chat",
        body: {
          provider: selectedProvider,
          session_id: sessionId,
          tools_enabled: true,
        },
      }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [selectedProvider, sessionId],
  );

  const chatOptions = {
    transport,
    onFinish: () => {
      setIsThinking(false);
    },
    onError: () => {
      setIsThinking(false);
    },
  };

  const chat = useAIChat(chatOptions);

  // Sync thinking state with SDK status
  useEffect(() => {
    if (chat.status === "submitted" || chat.status === "streaming") {
      setIsThinking(true);
    } else {
      setIsThinking(false);
    }
  }, [chat.status, setIsThinking]);

  // Parse tool results and metadata from message parts in the last assistant message
  useEffect(() => {
    const msgs = chat.messages;
    const lastMessage = msgs[msgs.length - 1];
    if (!lastMessage || lastMessage.role !== "assistant") return;

    // AI SDK v5: tool results can be found in message.parts as ToolUIPart
    // Data annotations come via the data part scheme
    // For our custom SSE metadata, we parse from message metadata if available
    const msgMeta = lastMessage.metadata as Record<string, unknown> | undefined;
    if (msgMeta?.type === "metadata") {
      setLastMetadata({
        provider: msgMeta.provider as string,
        model: msgMeta.model as string,
        inputTokens: msgMeta.inputTokens as number,
        outputTokens: msgMeta.outputTokens as number,
        latencyMs: msgMeta.latencyMs as number,
        isFallback: msgMeta.isFallback as boolean,
      });
    }

    // Parse tool invocations from message parts
    const newToolResults: ToolResult[] = [];
    for (const part of lastMessage.parts ?? []) {
      const p = part as Record<string, unknown>;
      if (p.type === "tool-invocation") {
        const inv = p.toolInvocation as Record<string, unknown> | undefined;
        if (!inv) continue;
        if (
          inv.state === "result" &&
          !toolResultsRef.current.find(
            (t) => t.toolCallId === (inv.toolCallId as string),
          )
        ) {
          const res = inv.result as Record<string, unknown> | undefined;
          newToolResults.push({
            toolCallId: inv.toolCallId as string,
            toolName: inv.toolName as string,
            result: res ?? {},
            component: res?.component as string | undefined,
            requiresConfirmation: Boolean(res?.requiresConfirmation),
          });
        }
      }
    }

    if (newToolResults.length > 0) {
      toolResultsRef.current = [...toolResultsRef.current, ...newToolResults];
      setToolResultsVersion((v) => v + 1);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chat.messages, setLastMetadata]);

  const sendMessage = useCallback(
    async (content: string) => {
      if (!content.trim()) return;
      setInput("");
      toolResultsRef.current = [];
      setToolResultsVersion(0);
      await chat.sendMessage({ text: content });
    },
    [chat],
  );

  const handleSubmit = useCallback(
    async (e?: React.FormEvent) => {
      e?.preventDefault();
      if (!input.trim()) return;
      await sendMessage(input);
    },
    [input, sendMessage],
  );

  const handleInputChange = useCallback(
    (e: React.ChangeEvent<HTMLTextAreaElement | HTMLInputElement>) => {
      setInput(e.target.value);
    },
    [],
  );

  // Suppress unused variable warning from version tracking
  void toolResultsVersion;

  return {
    messages: chat.messages,
    status: chat.status,
    isLoading: chat.status === "submitted" || chat.status === "streaming",
    error: chat.error,
    sendMessage,
    input,
    setInput,
    handleSubmit,
    handleInputChange,
    toolResults: toolResultsRef.current,
    stop: chat.stop,
  };
}
