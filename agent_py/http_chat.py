"""OpenAI-compatible streaming chat (OpenAI, Ollama, Gemini OpenAI API, …)."""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any, cast

import httpx

from agent_py.http_types import ChatMessage

DEFAULT_TIMEOUT = httpx.Timeout(300.0, connect=15.0)


def normalize_openai_base(base: str) -> str:
    b = base.rstrip("/")
    if not b.endswith("/v1"):
        b = f"{b}/v1"
    return b


def chat_completions_url(base_url: str) -> str:
    """
    OpenAI: ``.../v1/chat/completions``.

    Google Gemini (OpenAI-compatible): ``.../v1beta/openai/chat/completions`` — no
    extra ``/v1`` *between* ``openai`` and ``chat`` (that path returns 404).
    """
    b = base_url.rstrip("/")
    if "generativelanguage.googleapis.com" in b and "/openai" in b:
        if b.endswith("/openai/v1"):
            b = b[: -len("/v1")]
        return f"{b}/chat/completions"
    return f"{normalize_openai_base(base_url)}/chat/completions"


def model_for_openai_api(model: str) -> str:
    m = model.strip()
    ml = m.lower()
    for prefix in ("openai/", "oai/"):
        if ml.startswith(prefix):
            return m.split("/", 1)[1]
    if ml.startswith("google/"):
        return m.split("/", 1)[1]
    return m


@dataclass(frozen=True, slots=True)
class StreamEnd:
    """End of a streamed completion turn: reason from the API and parsed tool calls."""

    finish_reason: str | None
    tool_calls: list[dict[str, Any]]


def _is_gemini_openai_url(base_url: str) -> bool:
    b = (base_url or "").lower()
    return "generativelanguage.googleapis.com" in b and "openai" in b


def _gemini_ensure_thought_signatures_in_tool_calls(
    base_url: str, calls: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """
    Gemini 3+ requires `extra_content.google.thought_signature` on tool calls
    (especially the first) when resubmitting history. If the stream never sent
    it, the validator accepts a documented placeholder (last resort).
    """
    if not calls or not _is_gemini_openai_url(base_url):
        return calls
    out: list[dict[str, Any]] = []
    for i, c in enumerate(calls):
        c2 = dict(c)
        ex = c2.get("extra_content")
        has_sig = (
            isinstance(ex, dict)
            and isinstance(ex.get("google"), dict)
            and "thought_signature" in (ex.get("google") or {})
        )
        if not has_sig and i == 0:
            c2["extra_content"] = {
                "google": {
                    "thought_signature": "skip_thought_signature_validator",
                },
            }
        out.append(c2)
    return out


class _ToolCallStreamAccumulator:
    """Merge OpenAI-style streaming tool_call deltas (index-keyed, partial arguments)."""

    def __init__(self) -> None:
        self._slots: dict[int, dict[str, Any]] = {}

    def add_delta(self, parts: list[dict[str, Any]] | None) -> None:
        if not parts:
            return
        for p in parts:
            idx = p.get("index", 0)
            if not isinstance(idx, int):
                try:
                    idx = int(idx)
                except (TypeError, ValueError):
                    idx = 0
            s: dict[str, Any] = self._slots.setdefault(
                idx,
                {"id": "", "name": "", "arguments": ""},
            )
            if p.get("id"):
                s["id"] = str(p["id"])
            fn = p.get("function")
            if isinstance(fn, dict):
                if fn.get("name"):
                    s["name"] = str(fn["name"])
                s["arguments"] = str(s.get("arguments", "")) + str(fn.get("arguments", "") or "")
            ex = p.get("extra_content")
            if isinstance(ex, dict):
                s["extra_content"] = ex

    def to_openai_tool_calls(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for idx in sorted(self._slots.keys()):
            s = self._slots[idx]
            n = (s.get("name") or "").strip()
            if not n:
                continue
            tid = s.get("id") or f"call_{idx}"
            item: dict[str, Any] = {
                "id": tid,
                "type": "function",
                "function": {
                    "name": n,
                    "arguments": s.get("arguments") or "{}",
                },
            }
            ex = s.get("extra_content")
            if isinstance(ex, dict) and ex:
                item["extra_content"] = ex
            out.append(item)
        return out


def _chunks_from_sse_line(line: str) -> list[str]:
    s = line.strip()
    if not s.startswith("data:"):
        return []
    payload = s[5:].strip()
    if payload == "[DONE]":
        return []
    data: dict[str, Any] = json.loads(payload)
    out: list[str] = []
    for choice in data.get("choices", []) or []:
        delta = choice.get("delta") or {}
        t = delta.get("content")
        if t:
            out.append(t)
    return out


def _parse_sse_payload(payload: str) -> dict[str, Any] | None:
    if payload == "[DONE]":
        return None
    o = json.loads(payload)
    return o if isinstance(o, dict) else None


def iter_chat_for_turn(
    *,
    base_url: str,
    api_key: str | None,
    model: str,
    messages: list[ChatMessage],
    tools: list[dict[str, Any]] | None = None,
) -> Iterator[str | StreamEnd]:
    """
    Stream one model turn. Yields text chunks, then a single :class:`StreamEnd`.

    If ``tools`` is non-empty, the request includes OpenAI tool definitions.
    """
    url = chat_completions_url(base_url)
    headers: dict[str, str] = {
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
    }
    if api_key is not None and api_key != "":
        headers["Authorization"] = f"Bearer {api_key}"
    body: dict[str, Any] = {
        "model": model_for_openai_api(model),
        "messages": [dict(m) for m in messages],
        "stream": True,
    }
    if tools is not None and len(tools) > 0:
        body["tools"] = tools

    acc = _ToolCallStreamAccumulator()
    finish_reason: str | None = None
    with httpx.Client(timeout=DEFAULT_TIMEOUT) as client:
        with client.stream("POST", url, headers=headers, json=body) as response:
            if response.is_error:
                response.read()
            response.raise_for_status()
            for line in response.iter_lines():
                if not line:
                    continue
                s = line.strip()
                if not s.startswith("data:"):
                    continue
                pl = s[5:].strip()
                if pl == "[DONE]":
                    break
                obj = _parse_sse_payload(pl)
                if not obj:
                    continue
                for choice in obj.get("choices", []) or []:
                    cfr = choice.get("finish_reason")
                    if cfr is not None:
                        finish_reason = str(cfr)
                    delta = choice.get("delta")
                    if isinstance(delta, dict):
                        tc = delta.get("tool_calls")
                        if isinstance(tc, list) and all(isinstance(x, dict) for x in tc):
                            acc.add_delta(cast(list[dict[str, Any]], tc))
                        t = delta.get("content")
                        if t:
                            yield t

    calls = _gemini_ensure_thought_signatures_in_tool_calls(
        base_url, acc.to_openai_tool_calls()
    )
    if calls and (finish_reason is None or finish_reason == "stop"):
        finish_reason = "tool_calls"
    yield StreamEnd(finish_reason=finish_reason, tool_calls=calls)


def stream_chat(
    *,
    base_url: str,
    api_key: str | None,
    model: str,
    messages: list[ChatMessage],
) -> Iterator[str]:
    """Stream assistant text only (no tool definitions). For tests and non-tool callers."""
    for part in iter_chat_for_turn(
        base_url=base_url, api_key=api_key, model=model, messages=messages, tools=None
    ):
        if isinstance(part, StreamEnd):
            return
        yield part
