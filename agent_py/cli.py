"""Typer entrypoint: doctor, version."""

from __future__ import annotations

from importlib import metadata
from pathlib import Path
from typing import Annotated

import typer

from agent_py import __version__
from agent_py.config import load_config
from agent_py.providers import probe_anthropic, probe_gemini, probe_openai_compat
from agent_py.routing import resolve_provider_kind
from agent_py.terminal import print_doctor, print_version_line

app = typer.Typer(
    help="[bold bright_cyan]agent-py[/] — coding-agent style CLI.",
    rich_markup_mode="rich",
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
    model: Annotated[
        str | None,
        typer.Option(help="Model id to show which provider would be used (routing preview)."),
    ] = None,
    no_probe: Annotated[
        bool,
        typer.Option("--no-probe", help="Skip HTTP checks (config print only)."),
    ] = False,
) -> None:
    """Print version, config (redacted), routing, and optional live HTTP probes."""
    root = (project_root or Path.cwd()).resolve()
    cfg = load_config(project_root=root)
    kind = resolve_provider_kind(model, cfg)
    ver = _version()
    probes = None
    if not no_probe:
        probes = [
            probe_openai_compat(cfg),
            probe_anthropic(cfg),
            probe_gemini(cfg),
        ]
    print_doctor(
        project_root=root,
        version=ver,
        cfg=cfg,
        kind=kind,
        model=model,
        no_probe=no_probe,
        probes=probes,
    )


@app.command()
def version() -> None:
    """Print package version."""
    print_version_line(_version())


def main() -> None:
    app()


if __name__ == "__main__":
    main()
