# AI Agents: Zero to Architect

A practical learning path for understanding AI agent architecture. The repository combines concise explanations with runnable Python examples so you can study a concept, run it, and adapt it.

## Start here

1. Read [Agent Foundations](./00-foundations/01-agent-anatomy-and-selection.md) for agent anatomy, ReAct, workflows, MCP/A2A, and framework selection.
2. Explore the [LangGraph module](./01-langgraph/) for graph state, reducers, tool calling, checkpoints, human approval, and supervisor patterns.
3. Run the no-LLM example below before trying the LLM-backed scripts.

## What's included

| Path | Contents |
| --- | --- |
| [`00-foundations/`](./00-foundations/01-agent-anatomy-and-selection.md) | Core agent concepts and architecture choices |
| [`01-langgraph/`](./01-langgraph/) | Three guides and four runnable examples: basic graph, ReAct with memory, human-in-the-loop, and multi-agent supervisor |

More framework modules will be added as they are ready. Only the paths listed above are currently part of this repository.

## Quick start

Prerequisite: Python 3.10 or later.

```shell
git clone https://github.com/CHIRAG-TYAGI/ai-agents-zero-to-architect.git
cd ai-agents-zero-to-architect
python -m venv .venv
```

Activate the environment:

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
```

```shell
# macOS or Linux
source .venv/bin/activate
```

Install the LangGraph example dependencies:

```shell
python -m pip install -r 01-langgraph/code/requirements.txt
```

Run the basic state-graph lesson. It uses no LLM, API key, or cloud account:

```shell
python 01-langgraph/code/01_basic_state_graph.py
```

## Run the LLM-backed examples

The examples use Ollama by default. Install Ollama, make sure it is running, and download the default model:

```shell
ollama pull llama3.2
python 01-langgraph/code/02_react_agent_memory.py
```

The other LLM-backed examples are `03_hitl_approval_agent.py` and `04_multi_agent_supervisor.py` in the same `code/` directory. The human-approval example pauses and asks for a decision in the terminal.

To select a cloud provider, set `LLM_PROVIDER` and the provider's API key in your shell:

```powershell
# Windows PowerShell, for Gemini
$env:LLM_PROVIDER = "gemini"
$env:GOOGLE_API_KEY = "<your-key>"
```

```shell
# macOS or Linux, for Gemini
export LLM_PROVIDER=gemini
export GOOGLE_API_KEY="<your-key>"
```

For OpenAI, use `LLM_PROVIDER=openai` and set `OPENAI_API_KEY`. Never put real API keys in source files or commit them.

## License

No license file is currently included. Public visibility lets people view the repository, but reuse and redistribution terms are not specified yet.
