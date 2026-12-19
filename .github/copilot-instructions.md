# GitHub Copilot Repository Instructions

READ THIS ENTIRE FILE BEFORE staging, committing, or pushing any changes to GitHub.

## 1. Strict Privacy & Personal-File Guardrails

This workspace contains **both public learning modules and the owner's personal study/work notes**. You MUST NEVER leak, stage, commit, or push personal files or secrets.

### NEVER Stage, Commit, or Push:
- Any folder or file matching:
  - `personal/`, `private/`, `scratch/`
  - `*.personal.md`, `*.private.md`, `*.local.*`
  - `.env`, `.env.*`, `*.key`, `*.pem`, or any file containing API keys, passwords, or tokens
  - `.venv/`, `venv/`, `env/`, `__pycache__/`, `*.db`, `*.sqlite`
  - `.agents/`, `.vscode/`, `.idea/` (unless the user explicitly asks to commit them)
- Unorganized root draft/survey notes (`agentic-frameworks-notes.md` and root `01-*.md` to `06-*.md`) unless explicitly instructed by the user.

### ALLOWED Public Learning Structure (Default Push Scope):
Only stage files from explicitly approved public folders/files:
- `README.md`, `.gitignore`, `.github/copilot-instructions.md`
- `00-foundations/`
- `01-langgraph/`
- `02-google-adk/`
- `03-aws-strands-agentcore/`
- `04-azure-microsoft/`
- `05-openai-claude-sdks/`
- `06-oss-frameworks/`

## 2. Mandatory Pre-Commit & Pre-Push Checklist

Before running ANY `git commit` or `git push`:
1. **NEVER run `git add .` or `git add -A` blindly.** Always stage explicit paths (`git add <folder-or-file>`).
2. Run `git status --short` and verify no personal files, drafts, or `.env`/secret files are tracked or staged.
3. Run `git diff --cached` (or check staged files) to ensure no hardcoded API keys, personal file paths, or private notes are inside the staged diff.
4. Show the user the exact list of staged files and commit message, and wait for confirmation if there is any ambiguity about whether a file is personal or public.
