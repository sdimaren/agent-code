# agent-py

A small **Python CLI** for a coding-agent style workflow. The long-term plan is a streaming `prompt` command, a tool loop, and session persistence.

**Status:** **Phase 0** (packaging, config) and **Phase 1** (provider **routing**, `doctor` with **HTTP probes** for OpenAI-compatible, Anthropic, and **Gemini** bases, **Rich** output) are implemented.

## Requirements

- Python **3.11+** (for `python3` on your `PATH`)
- macOS or Linux, **bash** (optional repo launcher; see below)

## Run without manual venv setup

From the **repository root**:

```bash
chmod +x agent    # first time if needed
./agent --help
./agent doctor --no-probe
```

The `agent` script creates `.venv`, runs `pip install -e ".[dev]"` when needed, then runs the real CLI.

## Manual install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## API keys (`.env`)

```bash
cp .env.example .env
# edit .env; never commit secrets
```

## CLI look and feel

Output uses **Rich** (panels, tables, color). Disable color: `NO_COLOR=1 agent doctor --no-probe`.

## Commands

| Command | Purpose |
|--------|--------|
| `agent` / `pyagent` | Help and subcommands. |
| `agent doctor` | Version, path, **redacted** config, **routing**, **probes** (unless `--no-probe`). |
| `agent version` | Version string. |

```bash
agent doctor --model gpt-4o-mini
agent doctor --no-probe
agent doctor --project-root /path/to/project
```

## Configuration

Merge order: **`.agent.json`** → **`.env`** (dotenv) → **process environment** (wins for a given var).

| Variable | Role |
|----------|------|
| `OPENAI_API_KEY` / `OPENAI_BASE_URL` | OpenAI-compatible APIs. |
| `ANTHROPIC_API_KEY` / `ANTHROPIC_AUTH_TOKEN` / `ANTHROPIC_BASE_URL` | Anthropic. |
| `GOOGLE_API_KEY` / `GEMINI_API_KEY` / `GEMINI_BASE_URL` | Gemini (OpenAI-compatible base; default in `.env.example`). |

Nested keys in **`.agent.json`**: `openai`, `anthropic`, `google`, `gemini` (each may have `api_key` / `base_url` as applicable).

**Routing:** e.g. `gpt-*` → `openai-compat`, `claude*`, `openai/…`, `anthropic/…`, `gemini*`, `models/gemini*`, `google/gemini…` → `gemini`.

## What is not in this version

No `prompt` / chat yet, no tool loop, no session storage.

## Project layout

- `agent_py/` — `config`, `cli`, `routing`, `terminal`, `providers/`
- `tests/`
- `.github/workflows/` — CI
- `agent` — optional bash launcher

## Develop

```bash
ruff check agent_py tests
python -m pytest tests/ -v
mypy agent_py
```

## License

MIT
