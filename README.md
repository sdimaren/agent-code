# agent-py

A small **Python CLI** for a coding-agent style workflow.

**Status:** **Phase 0–1** (config, `doctor`, probes) plus an interactive **`agent chat`** with **streaming** (OpenAI-compatible API, including **Gemini**), a **local file tool loop** (read / write / list under the project root), and **optional JSONL** history under **`.agent/sessions/`**.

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
| `agent chat` | Interactive **streaming** chat; history in **`.agent/sessions/*.jsonl`** (optional `--no-save`). |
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

### Chat (terminal)

With a **Gemini** or **OpenAI** key in `.env`:

```bash
agent chat
# or explicit model:  agent chat --model gemini-3.1-flash-lite-preview
# named session:      agent chat --session work
# no disk:            agent chat --no-save
# one-line system:    agent chat --system "You are a helpful assistant."
# disable file tools: agent chat --no-tools
```

- **Default model** if you omit `--model`: `AGENT_MODEL` env, or a heuristic (e.g. `gemini-3.1-flash-lite-preview` when only a Google/Gemini key is set, else `gpt-4o-mini`).
- **Tool loop (local, OpenAI format):** the model can call **`read_file`**, **`write_file`**, and **`list_directory`** for paths under `--project-root` (default: cwd). The CLI streams each assistant turn, runs tools, and sends tool results back until the model answers without new tool calls. After **`write_file`**, a diff block is shown (like a typical “edit file” view): **Edit file** and path, **dotted** rules, two **line** columns, a **+ / −** gutter, then **Monokai**-highlighted code. **Add** lines use a full-row **green** (dark) background, **remove** lines **red**; unchanged context is dim, without that fill. Use **`--no-tools`** for plain text-only chat. **Gemini 3** (OpenAI compatibility) can return a **`thought_signature`** on tool calls; the client preserves **`extra_content`** from the stream, and for Gemini’s API base URL it fills in Google’s documented placeholder when a signature was not present (so the next request does not 400). Pass **`--no-tools`** if you use a model that does not support tool calling.
- **Persistence:** messages append to **`.agent/sessions/{session}.jsonl`** (default session name `default`, or `AGENT_SESSION` env). User, assistant, tool, and `tool_calls` are stored. Ignored by git (see `.gitignore`).

**Anthropic** in chat is not implemented yet; use a Gemini or OpenAI-compatible model.

## What is not in this version yet

Full Anthropic Messages client, and broader session features beyond JSONL.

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
