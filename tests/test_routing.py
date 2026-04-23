"""Provider routing heuristics."""

from __future__ import annotations

import pytest

from agent_py.config import (
    DEFAULT_ANTHROPIC_BASE,
    DEFAULT_GEMINI_BASE,
    DEFAULT_OPENAI_BASE,
    AgentConfig,
)
from agent_py.routing import ProviderKind, openai_base_is_non_default, resolve_provider_kind


def _cfg(
    *,
    oai_key: str | None = None,
    oai_base: str = DEFAULT_OPENAI_BASE,
    ant_key: str | None = None,
    ant_base: str = DEFAULT_ANTHROPIC_BASE,
    g_key: str | None = None,
    g_base: str = DEFAULT_GEMINI_BASE,
) -> AgentConfig:
    return AgentConfig(
        openai_api_key=oai_key,
        openai_base_url=oai_base,
        anthropic_api_key=ant_key,
        anthropic_base_url=ant_base,
        gemini_api_key=g_key,
        gemini_base_url=g_base,
    )


def test_default_no_model_prefers_openai_when_only_openai_key() -> None:
    c = _cfg(oai_key="sk-test")
    assert resolve_provider_kind(None, c) == ProviderKind.OPENAI_COMPAT


def test_default_no_model_prefers_anthropic_when_only_anthropic_key() -> None:
    c = _cfg(ant_key="ant-test")
    assert resolve_provider_kind(None, c) == ProviderKind.ANTHROPIC


def test_gpt_prefix_is_openai() -> None:
    c = _cfg()
    assert resolve_provider_kind("gpt-4o", c) == ProviderKind.OPENAI_COMPAT


def test_claude_prefix_is_anthropic() -> None:
    c = _cfg()
    assert resolve_provider_kind("claude-3-5-sonnet-20241022", c) == ProviderKind.ANTHROPIC


def test_openai_slash_prefix() -> None:
    c = _cfg()
    assert resolve_provider_kind("openai/gpt-4o", c) == ProviderKind.OPENAI_COMPAT


def test_non_default_base_url_in_env(monkeypatch: pytest.MonkeyPatch) -> None:
    c = _cfg()
    monkeypatch.setenv("OPENAI_BASE_URL", "http://127.0.0.1:11434/v1")
    assert resolve_provider_kind("llama3", c) == ProviderKind.OPENAI_COMPAT


def test_openai_base_is_non_default() -> None:
    assert not openai_base_is_non_default(_cfg())
    assert openai_base_is_non_default(
        _cfg(oai_base="http://127.0.0.1:11434/v1"),
    )


def test_default_no_model_prefers_gemini_when_only_google_key() -> None:
    c = _cfg(g_key="AIza-test")
    assert resolve_provider_kind(None, c) == ProviderKind.GEMINI


def test_gemini_model_name() -> None:
    c = _cfg()
    assert resolve_provider_kind("gemini-3.1-flash-lite-preview", c) == ProviderKind.GEMINI
    assert resolve_provider_kind("models/gemini-1.5-pro", c) == ProviderKind.GEMINI


def test_google_slash_gemini_prefix() -> None:
    c = _cfg()
    assert resolve_provider_kind("google/gemini-1.5-flash", c) == ProviderKind.GEMINI
