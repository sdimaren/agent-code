"""HTTP probes for agent doctor (read-only, bounded timeouts)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

import httpx

from agent_py.config import DEFAULT_GEMINI_BASE, AgentConfig

DEFAULT_TIMEOUT = httpx.Timeout(5.0, connect=2.0)


@dataclass(frozen=True)
class ProbeResult:
    name: str
    status: Literal["ok", "error", "skipped"]
    detail: str


def _normalize_openai_base(base: str) -> str:
    b = base.rstrip("/")
    if not b.endswith("/v1"):
        b = f"{b}/v1"
    return b


def _client_kwargs(transport: httpx.BaseTransport | None) -> dict[str, Any]:
    out: dict[str, Any] = {"timeout": DEFAULT_TIMEOUT}
    if transport is not None:
        out["transport"] = transport
    return out


def probe_openai_compat(
    config: AgentConfig,
    transport: httpx.BaseTransport | None = None,
) -> ProbeResult:
    """GET /v1/models (OpenAI-compatible, includes Ollama). Optional Bearer if key is set."""
    if not config.openai_base_url:
        return ProbeResult(
            name="openai-compat",
            status="skipped",
            detail="OPENAI_BASE_URL missing",
        )
    base = _normalize_openai_base(config.openai_base_url)
    url = f"{base}/models"
    try:
        headers: dict[str, str] = {}
        key = config.openai_api_key
        if key is not None and key != "":
            headers["Authorization"] = f"Bearer {key}"
        with httpx.Client(**_client_kwargs(transport)) as client:
            r: httpx.Response = client.get(url, headers=headers)
        if r.status_code == 200:
            return ProbeResult(
                name="openai-compat",
                status="ok",
                detail=f"GET {url} -> 200",
            )
        if r.status_code in (401, 403):
            return ProbeResult(
                name="openai-compat",
                status="ok",
                detail=f"GET {url} -> {r.status_code} (reachable; check API key for chat)",
            )
        return ProbeResult(
            name="openai-compat",
            status="error",
            detail=f"GET {url} -> {r.status_code} {r.text[:200]}",
        )
    except httpx.RequestError as e:
        return ProbeResult(name="openai-compat", status="error", detail=str(e))


def probe_anthropic(
    config: AgentConfig,
    transport: httpx.BaseTransport | None = None,
) -> ProbeResult:
    """GET /v1/models when the endpoint exists; otherwise key-only note."""
    if not config.anthropic_api_key:
        return ProbeResult(
            name="anthropic",
            status="skipped",
            detail="ANTHROPIC_API_KEY / ANTHROPIC_AUTH_TOKEN not set",
        )
    base = (config.anthropic_base_url or "https://api.anthropic.com").rstrip("/")
    url = f"{base}/v1/models"
    try:
        with httpx.Client(**_client_kwargs(transport)) as client:
            r = client.get(
                url,
                headers={
                    "x-api-key": config.anthropic_api_key,
                    "anthropic-version": "2023-06-01",
                },
            )
        if r.status_code == 200:
            return ProbeResult(
                name="anthropic",
                status="ok",
                detail=f"GET {url} -> 200",
            )
        if r.status_code in (401, 403):
            return ProbeResult(
                name="anthropic",
                status="error",
                detail=f"GET {url} -> {r.status_code} (invalid or missing key?)",
            )
        if r.status_code == 404:
            return ProbeResult(
                name="anthropic",
                status="ok",
                detail="Key set; GET /v1/models -> 404 (Messages API not probed here)",
            )
        return ProbeResult(
            name="anthropic",
            status="error",
            detail=f"GET {url} -> {r.status_code} {r.text[:120]}",
        )
    except httpx.RequestError as e:
        return ProbeResult(name="anthropic", status="error", detail=str(e))


def probe_gemini(
    config: AgentConfig,
    transport: httpx.BaseTransport | None = None,
) -> ProbeResult:
    """GET /v1/models on Google's OpenAI-compatible Gemini base (AI Studio / API key)."""
    if not config.gemini_api_key:
        return ProbeResult(
            name="gemini",
            status="skipped",
            detail="GOOGLE_API_KEY / GEMINI_API_KEY not set",
        )
    base = _normalize_openai_base(config.gemini_base_url or DEFAULT_GEMINI_BASE)
    url = f"{base}/models"
    try:
        with httpx.Client(**_client_kwargs(transport)) as client:
            r = client.get(
                url,
                headers={"Authorization": f"Bearer {config.gemini_api_key}"},
            )
        if r.status_code == 200:
            return ProbeResult(
                name="gemini (OpenAI API)",
                status="ok",
                detail=f"GET {url} -> 200",
            )
        if r.status_code in (401, 403):
            return ProbeResult(
                name="gemini (OpenAI API)",
                status="ok",
                detail=f"GET {url} -> {r.status_code} (reachable; check API key)",
            )
        return ProbeResult(
            name="gemini (OpenAI API)",
            status="error",
            detail=f"GET {url} -> {r.status_code} {r.text[:200]}",
        )
    except httpx.RequestError as e:
        return ProbeResult(name="gemini (OpenAI API)", status="error", detail=str(e))
