"""Load/save chat history as JSONL (one JSON object per line, OpenAI-style messages)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, cast

from agent_py.http_types import ChatMessage


def default_session_name() -> str:
    return os.environ.get("AGENT_SESSION", "default")


def session_path(root: Path, name: str) -> Path:
    return root / ".agent" / "sessions" / f"{name}.jsonl"


def _coerce_message(o: dict[str, Any]) -> ChatMessage | None:
    role = o.get("role", "user")
    if role not in ("system", "user", "assistant", "tool"):
        return None
    if role == "tool" and o.get("tool_call_id") is None:
        return None
    return cast(ChatMessage, o)


def load_messages(path: Path) -> list[ChatMessage]:
    if not path.is_file():
        return []
    out: list[ChatMessage] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            raw: object = json.loads(line)
            if not isinstance(raw, dict):
                continue
            m = _coerce_message(raw)
            if m is not None:
                out.append(m)
    return out


def append_message(path: Path, msg: ChatMessage) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(dict(msg), ensure_ascii=False) + "\n")
