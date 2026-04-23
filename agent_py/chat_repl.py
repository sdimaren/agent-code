"""Interactive terminal chat (OpenAI-compatible streaming, e.g. Gemini) with tool loop."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any, cast

import httpx
import typer
from rich import box
from rich.console import Console
from rich.panel import Panel

from agent_py.chat_session import (
    append_message,
    default_session_name,
    load_messages,
    session_path,
)
from agent_py.code_diff import print_file_edit_diff
from agent_py.config import AgentConfig, load_config
from agent_py.http_chat import StreamEnd, iter_chat_for_turn
from agent_py.http_types import ChatMessage
from agent_py.local_tools import OPENAI_TOOL_DEFINITIONS, run_tool
from agent_py.routing import ProviderKind, resolve_provider_kind

_MAX_TOOL_ROUNDS = 24

console = Console(highlight=False, stderr=False)


def _default_model(config: AgentConfig) -> str:
    env = os.environ.get("AGENT_MODEL")
    if env and env.strip():
        return env.strip()
    k = resolve_provider_kind(None, config)
    if k == ProviderKind.GEMINI:
        return "gemini-3.1-flash-lite-preview"
    if k == ProviderKind.ANTHROPIC:
        return "claude-3-5-sonnet-20241022"
    return "gpt-4o-mini"


def _pick_openai_stack(config: AgentConfig, model: str) -> tuple[str, str | None, str]:
    kind = resolve_provider_kind(model, config)
    if kind == ProviderKind.GEMINI:
        if not config.gemini_api_key:
            raise ValueError("Set GOOGLE_API_KEY or GEMINI_API_KEY for Gemini models.")
        return (config.gemini_base_url, config.gemini_api_key, model)
    if kind == ProviderKind.OPENAI_COMPAT:
        return (config.openai_base_url, config.openai_api_key, model)
    if kind == ProviderKind.ANTHROPIC:
        raise ValueError(
            "Anthropic chat is not implemented. Use a Gemini or OpenAI-compatible model.",
        )
    if config.gemini_api_key and not config.openai_api_key:
        return (config.gemini_base_url, config.gemini_api_key, model)
    if config.openai_api_key and not config.gemini_api_key:
        return (config.openai_base_url, config.openai_api_key, model)
    if config.openai_api_key:
        return (config.openai_base_url, config.openai_api_key, model)
    if config.gemini_api_key:
        return (config.gemini_base_url, config.gemini_api_key, model)
    raise ValueError(
        "Set GOOGLE_API_KEY, GEMINI_API_KEY, and/or OPENAI_API_KEY, or use --model.",
    )


def _assistant_text_and_tool_end(
    *,
    base: str,
    key: str | None,
    model_use: str,
    messages: list[ChatMessage],
    tools: list[dict[str, Any]] | None,
    first_header: bool,
) -> tuple[str, StreamEnd]:
    if first_header:
        console.print("[bold green]Assistant:[/] ", end="")
    else:
        console.print("\n[dim]  ↪ [/] ", end="")
    text_out: list[str] = []
    end: StreamEnd | None = None
    for part in iter_chat_for_turn(
        base_url=base, api_key=key, model=model_use, messages=messages, tools=tools
    ):
        if isinstance(part, str):
            text_out.append(part)
            sys.stdout.write(part)
            sys.stdout.flush()
        else:
            end = part
    if end is None:
        end = StreamEnd(finish_reason=None, tool_calls=[])
    return "".join(text_out), end


def _append_assistant(
    spath: Path | None, messages: list[ChatMessage], m: ChatMessage
) -> None:
    messages.append(m)
    if spath is not None:
        append_message(spath, m)


def run_chat(
    *,
    project_root: Path,
    model: str | None,
    session: str | None,
    no_save: bool,
    system: str | None,
    no_tools: bool,
) -> None:
    """Run REPL: stream assistant text; optional tools; JSONL under .agent/sessions/."""
    cfg = load_config(project_root=project_root)
    model_f = (model or "").strip() or _default_model(cfg)
    try:
        base, key, model_use = _pick_openai_stack(cfg, model_f)
    except ValueError as e:
        raise typer.BadParameter(str(e)) from e

    name = (session or "").strip() or default_session_name()
    spath: Path | None = None
    if not no_save:
        spath = session_path(project_root, name)

    messages: list[ChatMessage] = []
    if spath is not None:
        messages = load_messages(spath)
    if system and not messages:
        m0: ChatMessage = {"role": "system", "content": system}
        messages = [m0]
        if spath is not None:
            append_message(spath, m0)

    tool_schemas: list[dict[str, Any]] | None
    if no_tools:
        tool_schemas = None
    else:
        tool_schemas = OPENAI_TOOL_DEFINITIONS

    ptxt = f"[bold]Model[/] {model_use}\n[dim]Session[/] {name}"
    if spath is not None:
        ptxt += f"\n[dim]{spath}[/dim]"
    else:
        ptxt += "\n[dim]--no-save (not persisted)[/dim]"
    if tool_schemas is not None:
        ptxt += "\n[dim]Tools: read_file, write_file, list_directory (project root)[/dim]"
    else:
        ptxt += "\n[dim]Tools off (--no-tools)[/dim]"
    console.print(
        Panel(
            ptxt,
            title="[bold]agent-py chat[/]",
            border_style="cyan",
            box=box.ROUNDED,
        )
    )
    console.print(
        "[dim]exit · quit · /q  —  [Ctrl+D] to leave[/]\n",
        end="",
    )

    while True:
        try:
            line = input("You: ")
        except (EOFError, KeyboardInterrupt):
            console.print()
            break
        user = line.strip()
        if not user:
            continue
        low = user.lower()
        if low in ("exit", "quit", "/q", "/exit"):
            break
        umsg: ChatMessage = {"role": "user", "content": user}
        messages.append(umsg)
        if spath is not None:
            append_message(spath, umsg)

        sub_turn = 0
        while sub_turn < _MAX_TOOL_ROUNDS:
            try:
                text, s_end = _assistant_text_and_tool_end(
                    base=base,
                    key=key,
                    model_use=model_use,
                    messages=messages,
                    tools=tool_schemas,
                    first_header=sub_turn == 0,
                )
            except httpx.HTTPStatusError as e:
                console.print()
                try:
                    e.response.read()
                except Exception:
                    pass
                try:
                    body = (e.response.text or "")[:300]
                except Exception:
                    body = ""
                raise typer.BadParameter(
                    f"HTTP {e.response.status_code}: {body or '(no body)'}",
                ) from e
            except httpx.RequestError as e:
                console.print()
                raise typer.BadParameter(str(e)) from e

            calls = s_end.tool_calls
            if not calls:
                amsg: ChatMessage = {
                    "role": "assistant",
                    "content": text,
                }
                _append_assistant(spath, messages, amsg)
                print()
                break

            a_ct: str | None = text
            if not a_ct or not a_ct.strip():
                a_ct = None
            amsg_tool: ChatMessage = cast(
                ChatMessage,
                {
                    "role": "assistant",
                    "content": a_ct,
                    "tool_calls": calls,
                },
            )
            _append_assistant(spath, messages, amsg_tool)
            for tc in calls:
                raw_fn = tc.get("function")
                fn: dict[str, Any] = raw_fn if isinstance(raw_fn, dict) else {}
                tname = str(fn.get("name", ""))
                targs = str(fn.get("arguments", "{}"))
                tid = str(tc.get("id", "call_0"))
                preview = targs[:120] + ("…" if len(targs) > 120 else "")
                console.print(f"[dim]  → {tname}({preview})[/dim]")
                tr = run_tool(tname, targs, project_root=project_root)
                if tr.has_diff():
                    assert tr.diff_rel is not None and tr.diff_new is not None
                    print_file_edit_diff(
                        console,
                        rel_path=tr.diff_rel,
                        old_text=tr.diff_old,
                        new_text=tr.diff_new,
                    )
                tmsg: ChatMessage = {
                    "role": "tool",
                    "tool_call_id": tid,
                    "content": tr.message,
                }
                _append_assistant(spath, messages, tmsg)
            sub_turn += 1
        else:
            raise typer.BadParameter(
                f"Stopped after {_MAX_TOOL_ROUNDS} tool rounds (limit).",
            )
