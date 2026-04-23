"""doctor command prints version, config, routing."""

from __future__ import annotations

from typer.testing import CliRunner

from agent_py.cli import app

runner = CliRunner()


def test_doctor_succeeds_and_shows_version_and_config() -> None:
    result = runner.invoke(
        app,
        ["doctor", "--no-probe", "--model", "gpt-4o-mini"],
    )
    assert result.exit_code == 0, result.output
    out = result.stdout
    assert "agent-py" in out
    assert "OPENAI_BASE_URL" in out
    assert "OPENAI_API_KEY" in out
    assert "ANTHROPIC_BASE_URL" in out
    assert "ANTHROPIC" in out
    assert "GEMINI_BASE_URL" in out
    assert "Routing" in out
    assert "gpt-4o-mini" in out
    assert "openai-compat" in out
    assert "Probes skipped" in out
