"""Terminal diff display."""

from __future__ import annotations

from io import StringIO

from rich.console import Console

from agent_py.code_diff import print_file_edit_diff


def test_print_file_edit_diff_runs() -> None:
    c = Console(file=StringIO(), width=100, color_system="truecolor", force_terminal=True)
    print_file_edit_diff(
        c,
        rel_path="f.py",
        old_text="x=1",
        new_text="x=1\ny=2",
    )
    buf = c.file
    assert buf is not None
    s = buf.getvalue()
    assert "Edit file" in s and "f.py" in s
