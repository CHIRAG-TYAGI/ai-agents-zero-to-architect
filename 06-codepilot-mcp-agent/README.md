# 06 — CodePilot MCP: Local ReAct Coding Agent & Web IDE

**CodePilot MCP** is a workspace-scoped local coding agent built with an **8-turn ReAct loop**, an **official MCP Python 2.x stdio tool server**, **explicit Human-in-the-Loop (HITL) approval gates** for every mutation, and a **zero-build FastAPI Web IDE** alongside the CLI runner.

> **Safety model:** Every file write, exact edit, and verification command requires explicit human approval (`y`/`yes` in CLI or **Approve** card in the Web UI) before execution, and all file/command operations are constrained by path-containment and command-allowlist guards.

---

## Architecture Overview

```mermaid
flowchart LR
    U[Developer<br/>CLI / Web IDE] -->|Task Prompt| A[Agent Runtime<br/>coder_agent.py / coder_web.py]
    A <-->|SSE Stream + Tools| L[OpenAI-Compatible LLM<br/>Ollama / vLLM / Kaggle Tunnel]
    A -->|Read-Only Tools| M[MCP Tool Server<br/>coder_mcp.py]
    A -->|Mutating Tools| H{Human Approval Gate<br/>Diff / Content / Command}
    H -->|Approved| M
    H -->|Declined| A
    M -->|Sandboxed I/O & Allowlist| W[(Selected Workspace)]
```

### Core Components

| File | Responsibility |
| :--- | :--- |
| [`coder_mcp.py`](./coder_mcp.py) | Official MCP `2.x` (`MCPServer`) stdio server exposing 7 workspace tools with path traversal, reparse-point/symlink, secret-file, and command-allowlist guards (`CRLF`-preserving edits included). |
| [`llm_client.py`](./llm_client.py) | Async OpenAI-compatible `/v1/chat/completions` SSE client reassembling streamed text, reasoning traces, tool-call arguments, and usage metrics (requires `[DONE]`, avoids leaking response bodies in errors). |
| [`coder_agent.py`](./coder_agent.py) | CLI ReAct coding agent (`MAX_ITERATIONS = 8`) connecting to `coder_mcp.py` over stdio, pruning old tool outputs, previewing edits before approval, and displaying diffs via `rich`. |
| [`coder_web.py`](./coder_web.py) | Localhost-only FastAPI server (`127.0.0.1:8085`) powering the Web IDE (`/api/health`, `/api/workspace`, `/api/files`, `/api/file`, `/api/approve`, `/api/chat/stream` SSE). Keeps `LLM_API_KEY` strictly server-side. |
| [`static/`](./static/) | Zero-build frontend (`index.html`, `styles.css`, `app.js`): full-width workspace layout, 5 switchable themes, top-bar **Files** drawer, rich Markdown + Artifacts viewer (Copy/Download), **Export** chat to `.md`, and live HITL diff approval cards. |
| [`test_*.py`](./test_coder_web.py) | Unit and integration suite (`pytest`) covering path security, CRLF edit preservation, SSE streaming/error handling, CLI approval gating, and FastAPI Web IDE routes/UI assets. |

---

## Available MCP Tools

| Tool | Mode | Purpose |
| :--- | :--- | :--- |
| `list_files(subdir=".", max_depth=3)` | Read-only | Lists workspace files while skipping `.git`, `.venv`, `node_modules`, `__pycache__`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`, and hidden/reparse entries. |
| `search_code(pattern, file_glob="*")` | Read-only | Regex search across workspace text files (capped at 50 matching lines). |
| `read_file(path, start_line=1, end_line=120)` | Read-only | Reads numbered line ranges inside the workspace. |
| `preview_edit(path, old_text, new_text)` | Read-only | Validates an exact unique match and returns a unified diff without mutating disk. |
| `apply_edit(path, old_text, new_text)` | **Requires Approval** | Applies one exact, unique replacement (preserves Windows `CRLF` when the model sends `LF`). |
| `write_new_file(path, content, overwrite=false)` | **Requires Approval** | Creates a file; refuses to overwrite existing files unless `overwrite=True`. |
| `run_command(command, timeout_sec=30)` | **Requires Approval** | Runs allowlisted verification commands (`shell=False`, workspace `cwd`, `1–120s` timeout). |

---

## Security & Sandbox Controls

1. **Workspace Containment (`safe_path`)**:
   - Rejects absolute paths, `..` traversal, UNC/drive paths, Windows device names (`CON`, `NUL`, etc.), alternate data streams (`:`), and symlinks/junctions (including intermediate path components).
   - Blocks reading or writing `.env*`, `.git`, `.venv`, `*.key`, and `*.pem`.
2. **Command Allowlist (`run_command`)**:
   - Only permits:
     - `pytest` with `-q`, `-v`, or `-x`
     - `python -m py_compile` on existing workspace `.py` files
     - `git status` with optional `--short` or `--porcelain`
   - Rejects shell chaining (`&&`, `||`, `;`, `|`), redirection, and environment variable expansion.
3. **Human-in-the-Loop Verification**:
   - **CLI:** Prints the exact unified diff (`preview_edit`), file content, or command and accepts **only** `y` or `yes`. Declining returns `"User declined this action"` to the model.
   - **Web IDE:** Streams an `approval_required` SSE event and pauses the run (5-minute timeout). For edits, re-verifies the diff after approval and blocks mutation if the file changed while waiting.
4. **Server-Side Secrets & Localhost Binding**:
   - `LLM_API_KEY` stays in `.env` on the server and is never sent to the browser or `/api/health`.
   - Web server defaults to `127.0.0.1:8085` (do not expose publicly; there is no auth layer).

---

## Setup & Quick Start

Requirements: Python **3.11+**, and an OpenAI-compatible chat endpoint (local Ollama or remote GPU tunnel such as vLLM/Ollama on Colab or Kaggle).

### 1. Create virtual environment & install dependencies

```powershell
cd 06-codepilot-mcp-agent
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

### 2. Configure `.env`

Edit `.env` locally (never commit `.env` or real keys):

```dotenv
LLM_BASE_URL=https://your-llm-endpoint.example
LLM_API_KEY=your-endpoint-key
LLM_MODEL=qwen3:8b
WORKSPACE_ROOT=.
```

> `LLM_BASE_URL` must be the base origin **without** `/v1` — the client calls `/v1/chat/completions`, and the health check probes `/health` first and falls back to `/api/tags`.

### 3. Run the Web IDE

```powershell
python -m uvicorn coder_web:app --host 127.0.0.1 --port 8085
```

Or on Windows double-click `Start Mini Coder.bat`, then open `http://127.0.0.1:8085`.

Web IDE capabilities:
- **Full-width chat & turn timeline** with collapsible reasoning, live tool output console, and per-turn latency + token counts.
- **Top-bar `Files` drawer** to browse and inspect workspace files (read-only line viewer) + runtime **Change workspace** switcher.
- **Rich Markdown & Artifacts drawer** (`Copy`, `Artifact` side drawer, `Download`) for generated code blocks + **`Export`** chat to Markdown.
- **5 Themes:** Linear Dark, Tokyo Night, Nordic Frost, Monokai Amber, GitHub Light.

### 4. Run the CLI Coding Agent

```powershell
python coder_agent.py --workspace path\to\project "Inspect the repository and explain how its tests run"
```

### 5. Standalone MCP Stdio Server Config

```json
{
  "mcpServers": {
    "codepilot-mcp": {
      "command": "/path/to/06-codepilot-mcp-agent/.venv/bin/python",
      "args": ["/path/to/06-codepilot-mcp-agent/coder_mcp.py"],
      "env": { "WORKSPACE_ROOT": "/path/to/target-workspace" }
    }
  }
}
```

*(Built against official MCP Python `2.x` `MCPServer` with `transport="stdio"`.)*

---

## Tests & Validation

```powershell
python -m pytest -v
python -m py_compile llm_client.py coder_mcp.py coder_agent.py coder_web.py
```

All tests use isolated temporary workspaces and mocked HTTP/MCP transports (`test_symlink_escape_is_rejected_where_supported` automatically skips on Windows when OS symlink privileges are unavailable).

---

## Limits

This is an educational / local-developer coding agent, not a hardened multi-tenant service. Only point it at workspaces you trust: `pytest` executes repository test code, and terminal/UI approvals gate actions rather than sandboxing an untrusted Python interpreter.
