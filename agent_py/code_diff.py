"""
Terminal display of file edits—line numbers, +/− gutter, full-width red/green rows, syntax.
"""

from __future__ import annotations

import difflib
import re
from pathlib import Path
from typing import Literal

from rich.console import Console
from rich.rule import Rule
from rich.style import Style
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text

# Dark red / green (reference-style, high contrast in terminals)
_DEL_BG = "#4c0519"
_ADD_BG = "#14532d"
_DEL_FG = "#fecaca"
_ADD_FG = "#dcfce7"
_MAX_RENDER_LINES = 400

_LEX: dict[str, str] = {
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".py": "python",
    ".pyi": "python",
    ".rs": "rust",
    ".go": "go",
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".md": "markdown",
    ".sh": "bash",
    ".toml": "toml",
    ".html": "html",
    ".css": "css",
    ".sql": "sql",
}

_HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def _lexer_for_path(rel: str) -> str:
    return _LEX.get(Path(rel).suffix.lower(), "text")


def _iter_hunk_rows(
    unified_lines: list[str], *, max_rows: int
) -> tuple[
    list[tuple[Literal["ctx", "add", "del"], int | None, int | None, str]],
    bool,
]:
    o = 0
    n = 0
    rows: list[
        tuple[Literal["ctx", "add", "del"], int | None, int | None, str]
    ] = []
    truncated = False
    for line in unified_lines:
        raw = line.rstrip("\n")
        if raw.startswith("---") or raw.startswith("+++"):
            continue
        m = _HUNK.match(raw)
        if m:
            o = int(m.group(1))
            n = int(m.group(3))
            continue
        if len(rows) >= max_rows:
            truncated = True
            break
        if raw.startswith("-") and not raw.startswith("---"):
            rows.append(("del", o, None, raw[1:]))
            o += 1
        elif raw.startswith("+"):
            rows.append(("add", None, n, raw[1:]))
            n += 1
        else:
            if raw == "\\ No newline at end of file":
                continue
            body = raw[1:] if raw.startswith(" ") or raw.startswith("\t") else raw
            rows.append(("ctx", o, n, body))
            o += 1
            n += 1
    return rows, truncated


def _text_style_for(kind: Literal["ctx", "add", "del"]) -> tuple[Style | None, str | None]:
    if kind == "del":
        return Style(color=_DEL_FG, bgcolor=_DEL_BG), _DEL_BG
    if kind == "add":
        return Style(color=_ADD_FG, bgcolor=_ADD_BG), _ADD_BG
    return None, None


def _fmt_num(v: int | None) -> str:
    if v is None or v < 0:
        return "    "
    s = f"{v}"
    if len(s) > 4:
        s = s[-4:]
    return s.rjust(4)


def print_file_edit_diff(
    console: Console,
    *,
    rel_path: str,
    old_text: str | None,
    new_text: str,
) -> None:
    a = (old_text or "").splitlines(keepends=True)
    b = (new_text or "").splitlines(keepends=True)
    u = list(
        difflib.unified_diff(
            a,
            b,
            fromfile=f"a/{rel_path}",
            tofile=f"b/{rel_path}",
            n=3,
        )
    )
    if not u:
        return
    rows, truncated = _iter_hunk_rows(u, max_rows=_MAX_RENDER_LINES)
    if not rows and not truncated:
        return

    w = max(console.width, 40)
    code_w = max(20, w - 12)
    lexer = _lexer_for_path(rel_path)
    safe_path = rel_path.replace("[", "[[")

    console.print()
    console.print("[bold]Edit file[/]")
    console.print(f"[dim]{safe_path}[/]")
    console.print(Rule(characters="·", style="dim"))

    if rows:
        table = Table(
            box=None,
            show_header=False,
            show_edge=False,
            show_lines=False,
            padding=(0, 0),
            pad_edge=False,
            width=w,
        )
        table.add_column("", justify="right", width=4, no_wrap=True)
        table.add_column("", justify="right", width=4, no_wrap=True)
        table.add_column("", justify="center", width=2, no_wrap=True)
        table.add_column("code", overflow="crop", no_wrap=True, ratio=1)

        for kind, o_num, n_num, body in rows:
            t_style, bg = _text_style_for(kind)
            c_old = _fmt_num(o_num)
            c_new = _fmt_num(n_num)
            g = {"del": "-", "add": "+", "ctx": " "}[kind]
            if t_style is not None and bg is not None:
                t0 = Text(c_old, style=t_style)
                t1 = Text(c_new, style=t_style)
                tg = Text(f" {g} ", style=t_style)
                code = Syntax(
                    body,
                    lexer,
                    theme="monokai",
                    word_wrap=True,
                    code_width=code_w,
                    background_color=bg,
                )
                # Row `style=` can flatten Syntax/background; rely on cell styles.
                table.add_row(t0, t1, tg, code)
            else:
                table.add_row(
                    Text(c_old, style="dim"),
                    Text(c_new, style="dim"),
                    Text(f" {g} ", style="dim"),
                    Syntax(
                        body,
                        lexer,
                        theme="monokai",
                        word_wrap=True,
                        code_width=code_w,
                    ),
                )

        console.print(table)
    if truncated:
        dim = "dim"
        console.print(
            f"[{dim}]… (truncated; more than {_MAX_RENDER_LINES} diff line(s))[/]"
        )
    console.print(Rule(characters="·", style="dim"))
    console.print()


__all__ = ["print_file_edit_diff"]
