# AI Agents: Zero to Architect

A practical learning path for understanding AI agent architecture. The repository combines concise explanations with runnable Python examples so you can study concepts and run the examples.

> **Learning demos only:** Business-domain examples use synthetic inputs, mock rules, and model-generated text. They are not for processing real refunds, loan applications, insurance claims, production incidents, or live market research.

## Start here

1. Read [Agent Foundations](./00-foundations/01-agent-anatomy-and-selection.md) for agent anatomy, ReAct, workflows, MCP/A2A, and framework selection.
2. Explore the [LangGraph module](./01-langgraph/) for graph state, reducers, tool calling, checkpoints, human approval, and supervisor patterns.
3. Explore the [Google ADK module](./02-google-adk/) for the same concepts and 5 business-domain recipes rebuilt using `LlmAgent`, `SequentialAgent`, `ParallelAgent`, `LoopAgent`, and `BaseAgent`.
4. Explore the [CrewAI module](./03-crewai/) for `CrewAI Flows` (`@start`, `@listen`, `@router`) + focused `Crews` across the same 9 examples and Banking Capstone.
5. Run the no-LLM example below before trying the LLM-backed scripts.

## What's included

| Path | Contents |
| --- | --- |
| [`00-foundations/`](./00-foundations/01-agent-anatomy-and-selection.md) | Core agent concepts and architecture choices |
| [`01-langgraph/`](./01-langgraph/) | Five guides (basics, patterns, internals, business-domain recipes, and free Colab/Ollama setup) and nine runnable examples |
| [`02-google-adk/`](./02-google-adk/) | **Google ADK (GCP)**: Four guides (`LlmAgent`, Workflow Agents, Internals, 5 Business-Domain Recipes), step-by-step walkthroughs, nine examples + segregated Banking Capstone (`3 UIs`) |
| [`03-crewai/`](./03-crewai/) | **CrewAI**: Four guides (`Flows` + `Crews`, Internals, 5 Business-Domain Recipes), step-by-step walkthroughs, nine examples + segregated Banking Capstone |
| [`04-langchain-lcel-rag/`](./04-langchain-lcel-rag/) | **LangChain `1.x`, LCEL & RAG**: Three guides (`LCEL`, Structured Output, RAG, `create_agent` internals), step-by-step walkthroughs, and 4 runnable scripts |
| [`05-databricks-mosaic-ai/`](./05-databricks-mosaic-ai/) | **Databricks Mosaic AI (Free Edition)**: Mental model, connection guide, and runnable **FinTech Credit & Policy Copilot** (`UC Functions` + `Vector Search` + `LangGraph` + `MLflow` + `Databricks App`, with `$0` local offline mode) |
| [`06-codepilot-mcp-agent/`](./06-codepilot-mcp-agent/) | **CodePilot MCP**: Local 8-turn ReAct coding agent, official MCP `2.x` stdio tool server, explicit HITL diff/command approval gates, path/allowlist sandbox, and zero-build FastAPI Web IDE (5 themes, Files & Artifacts drawer) |

More framework modules will be added as they are ready. Only the paths listed above are currently part of this repository.
Step-by-step traces for the runnable examples are in [`01-langgraph/walkthroughs/`](./01-langgraph/walkthroughs/), [`02-google-adk/walkthroughs/`](./02-google-adk/walkthroughs/), [`03-crewai/walkthroughs/`](./03-crewai/walkthroughs/), and [`04-langchain-lcel-rag/walkthroughs/`](./04-langchain-lcel-rag/walkthroughs/).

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
python 01-langgraph/code/01_cyclic_state_graph.py
```

## Run the LLM-backed examples

The examples use Ollama by default. Install Ollama, make sure it is running, and download the default model:

```shell
ollama pull llama3.2
python 01-langgraph/code/02_react_checkpointed_agent.py
```

The other LLM-backed examples in `01-langgraph/code/` are `03_hitl_interrupt_gate.py`, `04_supervisor_agent_routing.py`, and the 5 business-domain multi-agent recipes (`05_ecommerce_refund_triage_hitl.py` through `09_market_research_mapreduce_reflection.py`). See [04-business-domain-recipes.md](./01-langgraph/04-business-domain-recipes.md) for architecture diagrams and use cases.

To run these examples from your PC using a free Colab GPU runtime, see [05-zero-cost-colab-ollama-setup.md](./01-langgraph/05-zero-cost-colab-ollama-setup.md). Colab GPU access is subject to availability and quotas.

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
