"""Local tool execution and project-root sandbox."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from agent_py.local_tools import run_tool


def test_write_file_diff_metadata() -> None:
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        j = json.dumps
        r0 = run_tool("write_file", j({"path": "x.txt", "content": "a\n"}), project_root=root)
        assert r0.has_diff() and r0.diff_old is None and r0.diff_new == "a\n"
        r1 = run_tool("write_file", j({"path": "x.txt", "content": "a\n"}), project_root=root)
        assert not r1.has_diff()
        r2 = run_tool("write_file", j({"path": "x.txt", "content": "b\n"}), project_root=root)
        assert r2.has_diff() and r2.diff_old == "a\n" and r2.diff_new == "b\n"


def test_read_write_list_roundtrip() -> None:
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        body = json.dumps({"path": "a/b.txt", "content": "hi"})
        w = run_tool("write_file", body, project_root=root)
        assert "Wrote" in w.message
        r = run_tool("read_file", json.dumps({"path": "a/b.txt"}), project_root=root)
        assert r.message == "hi"
        lout = run_tool("list_directory", json.dumps({"path": "."}), project_root=root)
        assert "a/" in lout.message


def test_rejects_path_outside_root() -> None:
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        err = run_tool("read_file", json.dumps({"path": "../../../etc/passwd"}), project_root=root)
        assert "Error" in err.message
        err2 = run_tool("read_file", json.dumps({"path": ".."}), project_root=root)
        assert "Error" in err2.message
