"""Doctor HTTP probes with mocked transport (no real network)."""

from __future__ import annotations

import httpx

from agent_py.config import (
    DEFAULT_ANTHROPIC_BASE,
    DEFAULT_GEMINI_BASE,
    DEFAULT_OPENAI_BASE,
    AgentConfig,
)
from agent_py.providers.doctor import probe_anthropic, probe_gemini, probe_openai_compat


def _base_cfg() -> AgentConfig:
    return AgentConfig(
        openai_api_key=None,
        openai_base_url=DEFAULT_OPENAI_BASE,
        anthropic_api_key=None,
        anthropic_base_url=DEFAULT_ANTHROPIC_BASE,
        gemini_api_key=None,
        gemini_base_url=DEFAULT_GEMINI_BASE,
    )


def test_probe_openai_200() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/v1/models") and request.method == "GET":
            return httpx.Response(200, json={"data": []})
        return httpx.Response(500)

    t = httpx.MockTransport(handler)
    cfg = AgentConfig(
        openai_api_key="dummy",
        openai_base_url=DEFAULT_OPENAI_BASE,
        anthropic_api_key=None,
        anthropic_base_url=DEFAULT_ANTHROPIC_BASE,
        gemini_api_key=None,
        gemini_base_url=DEFAULT_GEMINI_BASE,
    )
    r = probe_openai_compat(cfg, transport=t)
    assert r.status == "ok"
    assert "200" in r.detail


def test_probe_openai_401_reachable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, text="nope")

    cfg = AgentConfig(
        openai_api_key=None,
        openai_base_url="http://127.0.0.1:11434/v1",
        anthropic_api_key=None,
        anthropic_base_url=DEFAULT_ANTHROPIC_BASE,
        gemini_api_key=None,
        gemini_base_url=DEFAULT_GEMINI_BASE,
    )
    r = probe_openai_compat(cfg, transport=httpx.MockTransport(handler))
    assert r.status == "ok"
    assert "401" in r.detail


def test_probe_anthropic_skipped_no_key() -> None:
    cfg = _base_cfg()
    r = probe_anthropic(cfg, transport=httpx.MockTransport(lambda r: httpx.Response(500)))
    assert r.status == "skipped"


def test_probe_gemini_200() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if "v1/models" in request.url.path and request.method == "GET":
            return httpx.Response(200, json={"data": []})
        return httpx.Response(500)

    cfg = AgentConfig(
        openai_api_key=None,
        openai_base_url=DEFAULT_OPENAI_BASE,
        anthropic_api_key=None,
        anthropic_base_url=DEFAULT_ANTHROPIC_BASE,
        gemini_api_key="AIza-fake",
        gemini_base_url=DEFAULT_GEMINI_BASE,
    )
    r = probe_gemini(cfg, transport=httpx.MockTransport(handler))
    assert r.status == "ok"
    assert "200" in r.detail


def test_probe_gemini_skipped_no_key() -> None:
    r = probe_gemini(_base_cfg())
    assert r.status == "skipped"
