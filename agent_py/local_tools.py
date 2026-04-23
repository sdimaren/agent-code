"""Local tools for agent chat (read/write/list files under project root)."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from os.path import isabs
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class ToolResult:
    """Return value from a local tool. Optional fields drive the terminal file-diff view."""

    message: str
    diff_rel: str | None = None
    diff_old: str | None = None
    diff_new: str | None = None

    def has_diff(self) -> bool:
        if self.diff_rel is None or self.diff_new is None:
            return False
        return (self.diff_old or "") != self.diff_new

# Avoid loading huge files into the model by accident.
_MAX_READ_BYTES = 512_000

OPENAI_TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": (
                "Read a UTF-8 text file under the project root. "
                "Returns the file content or an error string."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path relative to the project root (e.g. src/main.py).",
                    },
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": (
                "Create or replace a text file under the project root. "
                "Parent directories are created if needed."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path relative to the project root.",
                    },
                    "content": {
                        "type": "string",
                        "description": "Full new file content.",
                    },
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_directory",
            "description": (
                "List non-hidden files and subdirectories in a path under the project root "
                "(names only, one per line)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": (
                            "Directory path under the project root; use . for the project root."
                        ),
                    },
                },
                "required": ["path"],
            },
        },
    },
]


def _under_root(root: Path, p: Path) -> None:
    # realpath: macOS often uses /var vs /private/var for the same temp dir; normalize both.
    r = Path(os.path.realpath(root))
    c = Path(os.path.realpath(p))
    if c == r or c.is_relative_to(r):
        return
    raise ValueError("Path escapes project root")


def _path_under_root_display(root: Path, p: Path) -> str:
    r = Path(os.path.realpath(root))
    c = Path(os.path.realpath(p))
    return str(c.relative_to(r))


def _safe_relpath(project_root: Path, rel: str) -> Path:
    r = (rel or ".").strip() or "."
    if isabs(r):
        raise ValueError("Invalid path")
    out = (project_root / r).resolve()
    _under_root(project_root, out)
    return out


def _read_file(args: dict[str, Any], project_root: Path) -> ToolResult:
    p = _safe_relpath(project_root, str(args.get("path", "")))
    if not p.is_file():
        return ToolResult(
            message=f"Error: not a file: {_path_under_root_display(project_root, p)}"
        )
    data = p.read_bytes()
    if len(data) > _MAX_READ_BYTES:
        return ToolResult(
            message=f"Error: file too large ({len(data)} bytes; max {_MAX_READ_BYTES})"
        )
    try:
        return ToolResult(message=data.decode("utf-8"))
    except UnicodeDecodeError as e:
        return ToolResult(message=f"Error: not valid UTF-8: {e}")


def _write_file(args: dict[str, Any], project_root: Path) -> ToolResult:
    p = _safe_relpath(project_root, str(args.get("path", "")))
    rel = _path_under_root_display(project_root, p)
    content = args.get("content", "")
    if not isinstance(content, str):
        content = str(content)
    before: str | None = p.read_text(encoding="utf-8") if p.is_file() else None
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return ToolResult(
        message=f"Wrote {len(content)} bytes to {rel}",
        diff_rel=rel,
        diff_old=before,
        diff_new=content,
    )


def _list_directory(args: dict[str, Any], project_root: Path) -> ToolResult:
    p = _safe_relpath(project_root, str(args.get("path", "")))
    if not p.is_dir():
        return ToolResult(
            message=f"Error: not a directory: {_path_under_root_display(project_root, p)}"
        )
    names = sorted(p.iterdir(), key=lambda x: (not x.is_dir(), x.name))
    out = []
    for n in names:
        if n.name.startswith("."):
            continue
        out.append(f"{n.name}{'/' if n.is_dir() else ''}")
    return ToolResult(message="\n".join(out) if out else "(empty)")


def run_tool(
    name: str,
    arguments_json: str,
    *,
    project_root: Path,
) -> ToolResult:
    try:
        args = json.loads(arguments_json or "{}")
    except json.JSONDecodeError as e:
        return ToolResult(message=f"Error: invalid JSON in arguments: {e}")
    if not isinstance(args, dict):
        return ToolResult(message="Error: tool arguments must be a JSON object")
    try:
        if name == "read_file":
            return _read_file(args, project_root)
        if name == "write_file":
            return _write_file(args, project_root)
        if name == "list_directory":
            return _list_directory(args, project_root)
    except ValueError as e:
        return ToolResult(message=f"Error: {e}")
    return ToolResult(message=f"Error: unknown tool {name!r}")
