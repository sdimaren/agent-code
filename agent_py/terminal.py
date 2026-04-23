"""Rich-based terminal output for the CLI."""

from __future__ import annotations

from pathlib import Path

from rich import box
from rich.console import Console, Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from agent_py.config import AgentConfig, redact_key
from agent_py.providers.doctor import ProbeResult
from agent_py.routing import ProviderKind

# Respects NO_COLOR; uses plain text when not a TTY
console = Console(highlight=False)


def _probe_style(status: str) -> str:
    if status == "ok":
        return "green"
    if status == "skipped":
        return "yellow"
    return "red"


def _probe_label(status: str) -> str:
    if status == "ok":
        return "ok"
    if status == "skipped":
        return "—"
    return "err"


def print_version_line(version: str) -> None:
    console.print(f"[bold]agent-py[/] [green]{version}[/]")


def print_doctor(
    *,
    project_root: Path,
    version: str,
    cfg: AgentConfig,
    kind: ProviderKind,
    model: str | None,
    no_probe: bool,
    probes: list[ProbeResult] | None,
) -> None:
    """Format doctor output: header panel, config table, routing, optional probes."""
    header = Group(
        Text.assemble(
            ("agent-py", "bold bright_cyan"),
            " ",
            (f"v{version}", "dim"),
        ),
        Text(str(project_root), style="dim"),
    )
    console.print(
        Panel(
            header,
            title="[bold]agent-py doctor[/]",
            border_style="bright_blue",
            box=box.ROUNDED,
            padding=(0, 1),
        )
    )

    cfg_table = Table(
        show_header=True,
        header_style="bold",
        box=box.SIMPLE,
        title="[bold]Config[/] [dim](redacted)[/dim]",
    )
    cfg_table.add_column("Variable", style="dim", no_wrap=True)
    cfg_table.add_column("Value")
    cfg_table.add_row("OPENAI_BASE_URL", str(cfg.openai_base_url))
    cfg_table.add_row("OPENAI_API_KEY", redact_key(cfg.openai_api_key))
    cfg_table.add_row("ANTHROPIC_BASE_URL", str(cfg.anthropic_base_url))
    cfg_table.add_row("ANTHROPIC key", redact_key(cfg.anthropic_api_key))
    cfg_table.add_row("GEMINI_BASE_URL", str(cfg.gemini_base_url))
    cfg_table.add_row("GOOGLE / GEMINI key", redact_key(cfg.gemini_api_key))
    console.print()
    console.print(cfg_table)

    console.print()
    kind_display = f"[magenta bold]{kind.value}[/magenta bold]"
    if model:
        console.print(
            f"[bold]Routing[/] [dim](preview)[/]\n  model:    [white]{model}[/]\n  "
            f"provider: {kind_display}"
        )
    else:
        console.print(
            f"[bold]Routing[/] [dim](default, no [cyan]--model[/])[/]\n  provider: {kind_display}"
        )

    if no_probe:
        console.print()
        console.print("[dim]Probes skipped[/] [yellow]--no-probe[/]")
        return

    if not probes:
        return

    p_table = Table(
        show_header=True,
        header_style="bold",
        box=box.SIMPLE,
        title="[bold]Probes[/]",
    )
    p_table.add_column("", width=3)
    p_table.add_column("Backend", style="cyan", no_wrap=True)
    p_table.add_column("Detail", overflow="fold")
    for p in probes:
        p_table.add_row(
            Text(_probe_label(p.status), style=_probe_style(p.status)),
            p.name,
            p.detail,
        )
    console.print()
    console.print(p_table)
