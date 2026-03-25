"""
Chat SSE endpoint — POST /api/chat

Streams AI responses using the Vercel AI SDK Data Stream Protocol for frontend
compatibility. Uses media_type="text/plain" (NOT text/event-stream).

Stream format (raw line-delimited, no SSE event: framing):
- 0: text delta (streamed token)
- 2: data (metadata, tool results)
- 9: tool call
- d: done
- e: error

Spec ref: Section 5 (AI Chat System), Section 13 Phase 3
"""

import json
import logging
import time
import uuid
from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from api.core.auth import get_current_user
from api.core.config import get_settings
from api.models.chat import ChatMetadata, ChatRequest
from api.services.llm.prompts import TRADING_SYSTEM_PROMPT
from api.services.llm.router import LLMRouter, LLMRouterConfig
from api.services.llm.tools import (
    CONFIRMATION_REQUIRED_TOOLS,
    execute_tool,
    get_tool_component_mapping,
    get_tool_definitions,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["chat"])

_llm_router: LLMRouter | None = None


def get_llm_router() -> LLMRouter:
    """Get or create the LLM router singleton."""
    global _llm_router
    if _llm_router is None:
        settings = get_settings()
        _llm_router = LLMRouter(
            LLMRouterConfig(
                anthropic_api_key=settings.anthropic_api_key,
                claude_model=settings.claude_model,
                openai_api_key=settings.openai_api_key,
                openai_base_url=settings.openai_base_url,
                openai_model=settings.openai_model,
                gemini_api_key=settings.gemini_api_key,
                gemini_model=settings.gemini_model,
                grok_api_key=settings.grok_api_key,
                grok_model=settings.grok_model,
                lmstudio_base_url=settings.lmstudio_base_url,
                lmstudio_model=settings.lmstudio_model,
                ollama_base_url=settings.ollama_base_url,
                ollama_model=settings.ollama_model,
                openclaw_base_url=settings.openclaw_base_url,
                openclaw_model=settings.openclaw_model,
                nemoclaw_base_url=settings.nemoclaw_base_url,
                nemoclaw_model=settings.nemoclaw_model,
            )
        )
    return _llm_router


# Vercel AI SDK Data Stream Protocol helpers
# These are raw line-delimited format (NOT SSE event: framing)


def _sse_text(text: str) -> str:
    """Text delta event — Vercel AI SDK protocol prefix 0:"""
    return f"0:{json.dumps(text)}\n"


def _sse_data(data: Any) -> str:
    """Data event for metadata/tool results — prefix 2:"""
    return f"2:{json.dumps([data])}\n"


def _sse_tool_call(tool_call: dict) -> str:
    """Tool call event — prefix 9:"""
    return f"9:{json.dumps(tool_call)}\n"


def _sse_done() -> str:
    """Done event — prefix d:"""
    return f"d:{json.dumps({'finishReason': 'stop'})}\n"


def _sse_error(message: str) -> str:
    """Error event — prefix e:"""
    return f"e:{json.dumps({'message': message})}\n"


@router.post("/chat")
async def chat_stream(request: ChatRequest, user: dict = Depends(get_current_user)):
    """Stream an AI chat response using the Vercel AI SDK Data Stream Protocol.

    The endpoint:
    1. Sends conversation to the LLM router (with provider selection)
    2. Streams text tokens as line-delimited data events
    3. When the LLM calls a tool, executes it and streams the result
    4. Persists user message + assistant response to chat history
    5. Emits metadata (provider, tokens, latency) at the end
    """
    start_time = time.monotonic()
    llm_router = get_llm_router()

    # Convert request messages to dict format for the LLM
    messages = [{"role": msg.role.value, "content": msg.content} for msg in request.messages]

    # Get tool definitions if enabled
    tools = get_tool_definitions() if request.tools_enabled else None
    component_map = get_tool_component_mapping()

    # Generate session ID if not provided
    session_id = request.session_id or str(uuid.uuid4())

    # Extract last user message for history persistence
    last_user_content = ""
    for msg in reversed(request.messages):
        if msg.role.value == "user":
            last_user_content = msg.content
            break

    async def event_generator():
        metadata = ChatMetadata()
        full_text_parts: list[str] = []

        try:
            # Persist the incoming user message
            try:
                from api.core.database import get_db_path
                from api.core.redis import get_redis_pool
                from api.services.chat_history import ChatHistoryService

                try:
                    redis = get_redis_pool()
                except RuntimeError:
                    redis = None
                history = ChatHistoryService(db_path=get_db_path(), redis=redis)
                await history.init()
                if last_user_content:
                    await history.save_message(session_id, "user", last_user_content)
            except Exception as hist_err:
                logger.warning("Failed to persist user message: %s", hist_err)
                history = None

            async for chunk in llm_router.stream(
                messages=messages,
                system_prompt=TRADING_SYSTEM_PROMPT,
                tools=tools,
                user_choice=request.provider.value,
            ):
                chunk_type = chunk.get("type", "")

                if chunk_type == "text":
                    full_text_parts.append(chunk["text"])
                    yield _sse_text(chunk["text"])

                elif chunk_type == "tool_use":
                    tool_name = chunk["name"]
                    tool_id = chunk.get("id", str(uuid.uuid4()))
                    tool_input = chunk.get("input", {})

                    # Emit tool call event
                    yield _sse_tool_call(
                        {
                            "toolCallId": tool_id,
                            "toolName": tool_name,
                            "args": tool_input,
                        }
                    )

                    # Execute the tool
                    tool_result = await execute_tool(tool_name, tool_input)

                    # Add component info if available
                    component = component_map.get(tool_name)
                    if component and "component" not in tool_result:
                        tool_result["component"] = component

                    # Emit tool result as data event
                    yield _sse_data(
                        {
                            "type": "tool_result",
                            "toolCallId": tool_id,
                            "toolName": tool_name,
                            "result": tool_result,
                            "component": component,
                            "requiresConfirmation": tool_name in CONFIRMATION_REQUIRED_TOOLS,
                        }
                    )

                elif chunk_type == "usage":
                    metadata.input_tokens = chunk.get("input_tokens", 0)
                    metadata.output_tokens = chunk.get("output_tokens", 0)
                    metadata.model = chunk.get("model", "")

                elif chunk_type == "provider_info":
                    metadata.provider = chunk.get("provider", "")
                    metadata.is_fallback = chunk.get("fallback", False)

                elif chunk_type == "error":
                    yield _sse_error(chunk.get("message", "Unknown error"))
                    return

                elif chunk_type == "done":
                    pass  # Will emit done after metadata

            # Persist the assistant response
            full_text = "".join(full_text_parts)
            if full_text and history is not None:
                try:
                    await history.save_message(
                        session_id,
                        "assistant",
                        full_text,
                        metadata=json.dumps(
                            {
                                "provider": metadata.provider,
                                "model": metadata.model,
                                "input_tokens": metadata.input_tokens,
                                "output_tokens": metadata.output_tokens,
                            }
                        ),
                    )
                except Exception as hist_err:
                    logger.warning("Failed to persist assistant message: %s", hist_err)

            # Emit metadata
            elapsed_ms = int((time.monotonic() - start_time) * 1000)
            metadata.latency_ms = elapsed_ms

            yield _sse_data(
                {
                    "type": "metadata",
                    "provider": metadata.provider,
                    "model": metadata.model,
                    "inputTokens": metadata.input_tokens,
                    "outputTokens": metadata.output_tokens,
                    "latencyMs": metadata.latency_ms,
                    "isFallback": metadata.is_fallback,
                    "sessionId": session_id,
                }
            )

            yield _sse_done()

        except Exception as e:
            logger.error("Chat stream error: %s", str(e))
            yield _sse_error(f"Chat error: {str(e)}")

    # IMPORTANT: Vercel AI SDK Data Stream Protocol uses text/plain, NOT text/event-stream.
    # The numeric prefix format (0:, 2:, 9:, d:, e:) is raw line-delimited.
    # See: https://ai-sdk.dev/docs/ai-sdk-ui/stream-protocol
    return StreamingResponse(
        event_generator(),
        media_type="text/plain",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


def _get_history_service():
    from api.core.database import get_db_path
    from api.core.redis import get_redis_pool
    from api.services.chat_history import ChatHistoryService

    try:
        redis = get_redis_pool()
    except RuntimeError:
        redis = None
    return ChatHistoryService(db_path=get_db_path(), redis=redis)


@router.get("/chat/sessions")
async def list_sessions(user: dict = Depends(get_current_user)):
    """List all chat sessions ordered by last activity."""
    service = _get_history_service()
    await service.init()
    sessions = await service.list_sessions()
    return {"sessions": sessions}


@router.get("/chat/sessions/{session_id}")
async def get_session(session_id: str, user: dict = Depends(get_current_user)):
    """Get a specific chat session with messages."""
    service = _get_history_service()
    await service.init()
    messages = await service.get_session_messages(session_id)
    return {"id": session_id, "messages": messages}
