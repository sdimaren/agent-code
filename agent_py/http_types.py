"""Shared message types for chat APIs (OpenAI-compatible, including tool calls)."""

from __future__ import annotations

from typing import Any, Literal, Required, TypedDict


class ChatMessage(TypedDict, total=False):
    role: Required[Literal["system", "user", "assistant", "tool"]]
    # Null when the model returns only tool_calls in that turn.
    content: str | None
    tool_calls: list[dict[str, Any]]
    tool_call_id: str
