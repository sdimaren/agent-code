# agent-py

A small **Python CLI** for a coding-agent style workflow. The long-term plan is to add provider backends, a streaming `prompt` command, a tool loop, and session persistence. **Right now the repo is a Phase 0 scaffold:** you get installable `agent` / `pyagent` entrypoints, configuration loading, a `doctor` command for local diagnostics, and automated checks in CI.

## Requirements

- Python **3.11+**

## Install (editable, for development)

```bash
cd agent-code   # repository root
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Commands

| Command | Purpose |
|--------|--------|
| `agent` | Show help and list subcommands. |
| `agent doctor` | Print the package version, resolved project root, and effective config (API keys **redacted**). Does **not** call the network. |
| `agent version` | Print the package version. |

`pyagent` is an alias of `agent`.

Override the project root (where `.agent.json` and `.env` are read from):

```bash
agent doctor --project-root /path/to/project
```

## Configuration

Settings are merged in this order, with **later sources overriding** when the same value is set in multiple places:

1. Optional **`.agent.json`** at the project root (nested `openai` and `anthropic` objects, with `api_key` and `base_url` fields).
2. **`.env`** in the project root, loaded with `python-dotenv` (does not override variables already set in the process).
3. **Process environment** (e.g. `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `ANTHROPIC_API_KEY`, `ANTHROPIC_BASE_URL`).

`agent doctor` shows the merged result: default API base URLs are used when not set, and secret values are only shown in redacted form.

## What is not in this version yet

There is no `prompt` command, no HTTP clients to model APIs, and no tool execution or session storage. Those are planned for later phases.

## Project layout (high level)

- `agent_py/` — package code (`config`, `cli`).
- `tests/` — pytest tests.
- `.github/workflows/` — CI (Ruff, pytest) on push and pull request.

## Develop

```bash
ruff check agent_py tests
python -m pytest tests/ -v
mypy agent_py
```

## License

MIT
