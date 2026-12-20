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
- `03-crewai/`
- `04-aws-strands-agentcore/`
- `05-azure-microsoft/`
- `06-openai-claude-sdks/`
- `07-oss-frameworks/`
- `08-mcp-and-a2a/`

## 2. Repository & Remote Verification Rules

- **Always verify the local git remote first:** Run `git remote -v` and `git branch --show-current` inside this workspace (`CHIRAG-TYAGI/ai-agents-zero-to-architect`, branch `main`). Never check or push to unrelated GitHub repositories (such as older standalone repos like `crew_ai`).
- **Keep the owner's two parent repositories separate:**
  - Agentic frameworks & multi-agent capstones belong in `ai-agents-zero-to-architect`.
  - Applied GenAI apps (such as Vision OCR) belong separately in `genai-zero-to-production`.
  - Never mix files, commits, or remotes between the two repositories.

## 3. Mandatory Pre-Commit & Pre-Push Checklist

Before running ANY `git commit` or `git push`:
1. **NEVER run `git add .` or `git add -A` blindly.** Always stage explicit paths (`git add <folder-or-file>`).
2. Run `git status --short` and verify no personal files, drafts, or `.env`/secret files are tracked or staged.
3. Run `git diff --cached` (or scan staged files) to ensure zero hardcoded API keys, real `.trycloudflare.com` tunnel URLs, local OS user paths, or private notes appear in the staged diff.
4. Show the user the exact repository remote, staged file list, and commit message, and wait for confirmation if there is any ambiguity about whether a file is personal or public.
