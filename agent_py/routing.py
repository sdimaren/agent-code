"""Resolve which backend would serve a model (v1 heuristics, env-style parity)."""

from __future__ import annotations

import os
import re
from enum import StrEnum

from agent_py.config import DEFAULT_GEMINI_BASE, DEFAULT_OPENAI_BASE, AgentConfig


class ProviderKind(StrEnum):
    OPENAI_COMPAT = "openai-compat"
    ANTHROPIC = "anthropic"
    GEMINI = "gemini"
    UNKNOWN = "unknown"


def _explicit_openai(model_lower: str) -> bool:
    return model_lower.startswith("openai/") or model_lower.startswith("oai/")


def _explicit_anthropic(model_lower: str) -> bool:
    return model_lower.startswith("anthropic/") or model_lower.startswith("claude/")


def openai_base_is_non_default(config: AgentConfig) -> bool:
    b = (config.openai_base_url or "").rstrip("/")
    return b != "" and b != DEFAULT_OPENAI_BASE.rstrip("/")


def gemini_base_is_non_default(config: AgentConfig) -> bool:
    b = (config.gemini_base_url or "").rstrip("/")
    return b != "" and b != DEFAULT_GEMINI_BASE.rstrip("/")


def resolve_provider_kind(model: str | None, config: AgentConfig) -> ProviderKind:
    """
    v1: explicit prefixes, known model families, then non-default OPENAI_BASE_URL
    and which keys are set.
    """
    m = (model or "").strip().lower()
    if not m:
        if openai_base_is_non_default(config) or (
            bool(config.openai_api_key) and not config.anthropic_api_key
        ):
            return ProviderKind.OPENAI_COMPAT
        if bool(config.anthropic_api_key) and not config.openai_api_key:
            return ProviderKind.ANTHROPIC
        if (
            bool(config.gemini_api_key)
            and not config.openai_api_key
            and not config.anthropic_api_key
        ):
            return ProviderKind.GEMINI
        return ProviderKind.OPENAI_COMPAT

    if _explicit_openai(m):
        return ProviderKind.OPENAI_COMPAT
    if _explicit_anthropic(m):
        return ProviderKind.ANTHROPIC

    if m.startswith("google/gemini") or (m.startswith("google/") and "gemini" in m):
        return ProviderKind.GEMINI
    if m.startswith("models/gemini") or re.match(r"^gemini", m):
        return ProviderKind.GEMINI

    if m.startswith("gpt-") or m.startswith("o1") or m.startswith("o3") or m.startswith("ft:"):
        return ProviderKind.OPENAI_COMPAT
    if "claude" in m or re.match(r"^claude", m) is not None:
        return ProviderKind.ANTHROPIC

    if openai_base_is_non_default(config) or bool(os.environ.get("OPENAI_BASE_URL")):
        return ProviderKind.OPENAI_COMPAT
    if gemini_base_is_non_default(config) or bool(os.environ.get("GEMINI_BASE_URL")):
        return ProviderKind.GEMINI
    if bool(config.anthropic_api_key) and not config.openai_api_key:
        return ProviderKind.ANTHROPIC
    if (
        bool(config.gemini_api_key)
        and not config.openai_api_key
        and not config.anthropic_api_key
    ):
        return ProviderKind.GEMINI
    if bool(config.openai_api_key) and not config.anthropic_api_key:
        return ProviderKind.OPENAI_COMPAT
    return ProviderKind.UNKNOWN
