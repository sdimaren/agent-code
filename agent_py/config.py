"""Config: merge .agent.json, .env, and environment (environment wins)."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

DEFAULT_ANTHROPIC_BASE = "https://api.anthropic.com"
DEFAULT_GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta/openai"
DEFAULT_OPENAI_BASE = "https://api.openai.com/v1"


def _read_agent_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _flatten_agent_file(data: dict[str, Any]) -> dict[str, str]:
    out: dict[str, str] = {}
    oai = data.get("openai")
    if isinstance(oai, dict):
        for file_k, env_k in (
            ("api_key", "OPENAI_API_KEY"),
            ("base_url", "OPENAI_BASE_URL"),
        ):
            v = oai.get(file_k)
            if v is not None and str(v) != "":
                out[env_k] = str(v)
    ant = data.get("anthropic")
    if isinstance(ant, dict):
        for file_k, env_k in (
            ("api_key", "ANTHROPIC_API_KEY"),
            ("base_url", "ANTHROPIC_BASE_URL"),
        ):
            v = ant.get(file_k)
            if v is not None and str(v) != "":
                out[env_k] = str(v)
    ggl = data.get("google")
    if isinstance(ggl, dict):
        for file_k, env_k in (("api_key", "GOOGLE_API_KEY"),):
            v = ggl.get(file_k)
            if v is not None and str(v) != "":
                out[env_k] = str(v)
    gmi = data.get("gemini")
    if isinstance(gmi, dict):
        for file_k, env_k in (("api_key", "GEMINI_API_KEY"), ("base_url", "GEMINI_BASE_URL")):
            v = gmi.get(file_k)
            if v is not None and str(v) != "":
                out[env_k] = str(v)
    return out


def _pick(
    *keys: str,
    file_flat: dict[str, str],
) -> str | None:
    """os.environ (after dotenv) wins over .agent.json file values for the same key."""
    for k in keys:
        v = os.environ.get(k)
        if v is not None and v != "":
            return v
    for k in keys:
        v = file_flat.get(k)
        if v is not None and v != "":
            return v
    return None


def load_merged_env(
    *,
    project_root: Path | None = None,
    load_dotenv_file: bool = True,
) -> dict[str, str | None]:
    root = project_root or Path.cwd()
    file_flat = _flatten_agent_file(_read_agent_json(root / ".agent.json"))
    if load_dotenv_file:
        load_dotenv(root / ".env", override=False)
    return {
        "OPENAI_API_KEY": _pick("OPENAI_API_KEY", file_flat=file_flat),
        "OPENAI_BASE_URL": _pick("OPENAI_BASE_URL", file_flat=file_flat),
        "ANTHROPIC_API_KEY": _pick(
            "ANTHROPIC_API_KEY",
            "ANTHROPIC_AUTH_TOKEN",
            file_flat=file_flat,
        ),
        "ANTHROPIC_AUTH_TOKEN": _pick("ANTHROPIC_AUTH_TOKEN", file_flat=file_flat),
        "ANTHROPIC_BASE_URL": _pick("ANTHROPIC_BASE_URL", file_flat=file_flat),
        "GOOGLE_API_KEY": _pick("GOOGLE_API_KEY", file_flat=file_flat),
        "GEMINI_API_KEY": _pick("GEMINI_API_KEY", file_flat=file_flat),
        "GEMINI_BASE_URL": _pick("GEMINI_BASE_URL", file_flat=file_flat),
    }


def _strip_trailing_slash(s: str | None) -> str | None:
    if s is None:
        return None
    t = s.rstrip("/")
    return t or None


@dataclass(frozen=True)
class AgentConfig:
    """Env-style API settings; used for routing and doctor (Phase 1+)."""

    openai_api_key: str | None
    openai_base_url: str
    anthropic_api_key: str | None
    anthropic_base_url: str
    gemini_api_key: str | None
    gemini_base_url: str

    @staticmethod
    def from_merged(merged: dict[str, str | None]) -> AgentConfig:
        akey = merged.get("ANTHROPIC_API_KEY") or merged.get("ANTHROPIC_AUTH_TOKEN")
        gkey = merged.get("GOOGLE_API_KEY") or merged.get("GEMINI_API_KEY")
        obu = merged.get("OPENAI_BASE_URL") or DEFAULT_OPENAI_BASE
        abu = merged.get("ANTHROPIC_BASE_URL") or DEFAULT_ANTHROPIC_BASE
        gbu = merged.get("GEMINI_BASE_URL") or DEFAULT_GEMINI_BASE
        o_stripped = _strip_trailing_slash(obu) or DEFAULT_OPENAI_BASE
        a_stripped = _strip_trailing_slash(abu) or DEFAULT_ANTHROPIC_BASE
        g_stripped = _strip_trailing_slash(gbu) or DEFAULT_GEMINI_BASE
        return AgentConfig(
            openai_api_key=merged.get("OPENAI_API_KEY"),
            openai_base_url=o_stripped,
            anthropic_api_key=akey,
            anthropic_base_url=a_stripped,
            gemini_api_key=gkey,
            gemini_base_url=g_stripped,
        )


def load_config(
    *,
    project_root: Path | None = None,
    load_dotenv_file: bool = True,
) -> AgentConfig:
    merged = load_merged_env(project_root=project_root, load_dotenv_file=load_dotenv_file)
    return AgentConfig.from_merged(merged)


def redact_key(key: str | None, show: int = 4) -> str:
    if not key:
        return "(not set)"
    if len(key) <= show * 2:
        return "****"
    return f"{key[:show]}…{key[-show:]}"
