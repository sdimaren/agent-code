"""Typer entrypoint (Phase 0: doctor only)."""

from __future__ import annotations

from importlib import metadata
from pathlib import Path
from typing import Annotated

import typer

from agent_py import __version__
from agent_py.config import load_config, redact_key

app = typer.Typer(
    help="agent-py — coding-agent style CLI.",
    no_args_is_help=True,
)
_package_name = "agent-py"


def _version() -> str:
    try:
        return metadata.version(_package_name)
    except metadata.PackageNotFoundError:
        return __version__


@app.command()
def doctor(
    project_root: Annotated[
        Path | None, typer.Option(help="Project root (default: cwd), for .agent.json / .env.")
    ] = None,
) -> None:
    """Print version and effective config (keys redacted). No network calls."""
    root = (project_root or Path.cwd()).resolve()
    cfg = load_config(project_root=root)
    typer.echo(f"agent-py {_version()}")
    typer.echo(f"Project root: {root}")
    typer.echo("Config (redacted):")
    typer.echo(f"  OPENAI_BASE_URL:    {cfg.openai_base_url}")
    typer.echo(f"  OPENAI_API_KEY:     {redact_key(cfg.openai_api_key)}")
    typer.echo(f"  ANTHROPIC_BASE_URL: {cfg.anthropic_base_url}")
    typer.echo(f"  ANTHROPIC key:      {redact_key(cfg.anthropic_api_key)}")


@app.command()
def version() -> None:
    """Print package version."""
    typer.echo(_version())


def main() -> None:
    app()


if __name__ == "__main__":
    main()
