"""OpenAI-style SSE line parsing and session helpers."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import agent_py.http_chat as http_chat
from agent_py.chat_session import append_message, load_messages, session_path
from agent_py.http_types import ChatMessage


def test_chat_completions_url_google_no_extra_v1() -> None:
    u = http_chat.chat_completions_url("https://generativelanguage.googleapis.com/v1beta/openai")
    assert u == "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
    assert "/openai/v1/chat" not in u


def test_chat_completions_url_openai() -> None:
    u = http_chat.chat_completions_url("https://api.openai.com/v1")
    assert u.endswith("/v1/chat/completions")


def test_chunks_from_sse_line() -> None:
    line = (
        "data: "
        + json.dumps(
            {
                "choices": [
                    {
                        "delta": {"content": "Hi"},
                    }
                ],
            }
        )
    )
    assert http_chat._chunks_from_sse_line(line) == ["Hi"]  # noqa: SLF001
    assert http_chat._chunks_from_sse_line("data: [DONE]") == []  # noqa: SLF001


def test_session_roundtrip() -> None:
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        p = session_path(root, "t1")
        a: ChatMessage = {"role": "user", "content": "hello"}
        append_message(p, a)
        b: ChatMessage = {"role": "assistant", "content": "yo"}
        append_message(p, b)
        loaded = load_messages(p)
        assert len(loaded) == 2
        assert loaded[0]["role"] == "user"
        assert loaded[1]["content"] == "yo"


def test_gemini_injects_thought_signature_placeholder_when_missing() -> None:
    base = "https://generativelanguage.googleapis.com/v1beta/openai"
    out = http_chat._gemini_ensure_thought_signatures_in_tool_calls(  # noqa: SLF001
        base,
        [
            {
                "id": "1",
                "type": "function",
                "function": {"name": "f", "arguments": "{}"},
            },
        ],
    )
    g = out[0].get("extra_content", {}).get("google", {})
    assert g.get("thought_signature") == "skip_thought_signature_validator"


def test_gemini_does_not_override_existing_thought_signature() -> None:
    base = "https://generativelanguage.googleapis.com/v1beta/openai"
    ex = {
        "extra_content": {
            "google": {"thought_signature": "token-from-api"},
        },
    }
    tc = {"id": "1", "type": "function", "function": {"name": "f", "arguments": "{}"}, **ex}
    out = http_chat._gemini_ensure_thought_signatures_in_tool_calls(base, [tc])
    assert out[0]["extra_content"]["google"]["thought_signature"] == "token-from-api"


def test_tool_stream_accumulator_merges_deltas() -> None:
    acc = http_chat._ToolCallStreamAccumulator()  # noqa: SLF001
    acc.add_delta(
        [
            {
                "index": 0,
                "id": "call_1",
                "function": {"name": "read_file", "arguments": '{"path"'},
            }
        ],
    )
    acc.add_delta(
        [
            {
                "index": 0,
                "function": {"arguments": ': "a/b.txt"}'},
            }
        ],
    )
    acc.add_delta(
        [
            {
                "index": 0,
                "extra_content": {"google": {"thought_signature": "sig-1"}},
            }
        ],
    )
    c = acc.to_openai_tool_calls()
    assert len(c) == 1
    assert c[0]["id"] == "call_1"
    assert c[0]["type"] == "function"
    assert c[0]["function"]["name"] == "read_file"
    assert c[0]["extra_content"]["google"]["thought_signature"] == "sig-1"
    assert json.loads(c[0]["function"]["arguments"]) == {"path": "a/b.txt"}


def test_session_saves_tool_messages() -> None:
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        p = session_path(root, "t2")
        t: ChatMessage = {
            "role": "tool",
            "tool_call_id": "c1",
            "content": "ok",
        }
        append_message(p, t)
        loaded = load_messages(p)
        assert len(loaded) == 1
        assert loaded[0]["role"] == "tool"
        assert loaded[0]["tool_call_id"] == "c1"
        assert loaded[0]["content"] == "ok"
