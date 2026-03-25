/**
 * Chat store — Zustand state for AI chat sessions and model selection.
 *
 * Manages:
 * - Active session ID
 * - Provider selection (Claude / LM Studio / OpenClaw / Auto)
 * - Last response metadata (tokens, latency, provider used)
 * - Thinking state
 *
 * Spec ref: Section 5 (AI Chat System), Section 16 M1 (model picker)
 */
import { create } from "zustand";
import { persist } from "zustand/middleware";

export type LLMProvider = "auto" | "claude" | "lmstudio" | "openclaw";

export interface ChatMetadata {
  provider: string;
  model: string;
  inputTokens: number;
  outputTokens: number;
  latencyMs: number;
  isFallback: boolean;
}

interface ChatSession {
  id: string;
  title: string;
  messageCount: number;
  lastMessage: string;
  provider: string;
  createdAt: string;
  updatedAt: string;
}

interface ChatState {
  // Session management
  activeSessionId: string;
  sessions: ChatSession[];
  setActiveSessionId: (id: string) => void;
  addSession: (session: ChatSession) => void;

  // Provider selection
  selectedProvider: LLMProvider;
  setProvider: (provider: LLMProvider) => void;

  // Last response metadata
  lastMetadata: ChatMetadata | null;
  setLastMetadata: (metadata: ChatMetadata) => void;

  // UI state
  isThinking: boolean;
  setIsThinking: (thinking: boolean) => void;
}

export const useChatStore = create<ChatState>()(
  persist(
    (set) => ({
      // Session management
      activeSessionId: "",
      sessions: [],
      setActiveSessionId: (id) => set({ activeSessionId: id }),
      addSession: (session) =>
        set((state) => ({ sessions: [session, ...state.sessions] })),

      // Provider selection — default to auto
      selectedProvider: "auto",
      setProvider: (provider) => set({ selectedProvider: provider }),

      // Metadata
      lastMetadata: null,
      setLastMetadata: (metadata) => set({ lastMetadata: metadata }),

      // UI state
      isThinking: false,
      setIsThinking: (thinking) => set({ isThinking: thinking }),
    }),
    {
      name: "kalamiq-chat",
      partialize: (state) => ({
        selectedProvider: state.selectedProvider,
        activeSessionId: state.activeSessionId,
      }),
    },
  ),
);
