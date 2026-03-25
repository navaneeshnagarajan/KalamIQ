"""
Multi-provider LLM service for KalamIQ Nova.

Providers:
- Claude (Anthropic SDK) — primary, best reasoning + tool use
- LM Studio (OpenAI-compat) — local Qwen3, fastest
- OpenClaw (OpenAI-compat) — local agent gateway, larger context

Spec ref: Section 5 (AI Chat System), Section 16 M1/M3 (router + fallback)
"""
