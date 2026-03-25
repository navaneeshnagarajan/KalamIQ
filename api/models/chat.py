"""
Pydantic models for the AI chat system.

Spec ref: Section 5 (AI Chat System), Section 16 M2 (chat history)
"""
from pydantic import BaseModel, Field
from typing import Any, Optional
from enum import Enum


class LLMProvider(str, Enum):
    CLAUDE = "claude"
    LMSTUDIO = "lmstudio"
    OPENCLAW = "openclaw"
    AUTO = "auto"


class ChatMessageRole(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
    TOOL = "tool"


class ChatMessageInput(BaseModel):
    """A single message in the conversation history (from frontend)."""
    role: ChatMessageRole
    content: str
    tool_call_id: Optional[str] = None


class ChatRequest(BaseModel):
    """Request body for POST /api/chat."""
    messages: list[ChatMessageInput]
    session_id: str = Field(default="", description="Chat session ID for history persistence")
    provider: LLMProvider = LLMProvider.AUTO
    tools_enabled: bool = True


class ToolCallResult(BaseModel):
    """Result of executing an AI tool call."""
    tool_call_id: str
    tool_name: str
    result: dict[str, Any]
    component: Optional[str] = None
    requires_confirmation: bool = False


class ChatMetadata(BaseModel):
    """Metadata for an AI response (trust & transparency)."""
    provider: str = ""
    model: str = ""
    confidence: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0
    is_fallback: bool = False


class ChatSessionSummary(BaseModel):
    """Summary of a chat session for the session list."""
    id: str
    title: str = ""
    message_count: int = 0
    last_message: str = ""
    provider: str = ""
    created_at: str = ""
    updated_at: str = ""
