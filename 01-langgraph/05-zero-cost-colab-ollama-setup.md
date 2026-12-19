# Run LangGraph on a Free Colab GPU with Ollama

This guide connects LangGraph running on your own Windows, macOS, or Linux
computer to Ollama running in a Google Colab GPU runtime. Colab GPU access is
subject to availability and quotas; select a T4 runtime if one is offered.

## Architecture overview

```mermaid
flowchart LR
    PC["Local PC<br/>LangGraph + model_provider.py"] -->|"HTTPS model requests"| Tunnel["HTTPS Tunnel<br/>https://&lt;your-tunnel&gt;.trycloudflare.com"]
    Tunnel --> GPU["Google Colab T4<br/>Ollama on port 11434"]
```

LangGraph and the example code stay on your computer. Ollama and its model run
in Colab. A temporary Cloudflare Quick Tunnel forwards HTTPS requests to the
Ollama service in the notebook.

> **Security and availability:** Quick Tunnels are temporary public endpoints,
> not authenticated access control. Anyone who obtains the URL may be able to
> submit inference requests. Use this only for disposable demos, never send
> secrets or private data, do not publish the generated URL, and stop the tunnel
> and Colab runtime when finished. Free GPU availability, session duration, and
> model speed are not guaranteed.

## Start Ollama and a tunnel in Colab

1. In Colab, create a notebook and select a T4 GPU runtime if available.
2. Install Ollama:

   ```bash
   !curl -fsSL https://ollama.com/install.sh | sh
   ```

3. If the installer did not start Ollama, start it bound to the notebook's
   loopback interface. Do not bind the service to all network interfaces:

   ```bash
   !nohup ollama serve >/tmp/ollama.log 2>&1 &
   !sleep 5
   !curl -fsS http://127.0.0.1:11434/api/tags
   ```

   If the health check fails, inspect `/tmp/ollama.log` and make sure only one
   Ollama server is running.

4. Pull the model you intend to use. `llama3.2` is a reasonable starting point;
   the 7B variants require more memory and may run slower:

   ```bash
   !ollama pull llama3.2
   !ollama pull qwen2.5:7b
   !ollama pull qwen2.5vl:7b
   ```

   Pull only the models you need. Lowering the context window to `4096` reduces
   memory pressure, but does not guarantee that every model will fit or run
   without an out-of-memory error.

5. Download `cloudflared` and start a temporary tunnel to Ollama's local port:

   ```bash
   !curl -L --fail --silent --show-error https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 -o /usr/local/bin/cloudflared
   !chmod +x /usr/local/bin/cloudflared
   !nohup cloudflared tunnel --url http://127.0.0.1:11434 >/tmp/cloudflared.log 2>&1 &
   !sleep 3
   !grep -oE 'https://[[:alnum:]-]+\.trycloudflare\.com' /tmp/cloudflared.log | head -n 1
   ```

   Copy the temporary HTTPS URL shown by the last command into your local
   terminal's `OLLAMA_BASE_URL` setting below. The URL is ephemeral and should
   be treated as sensitive. Do not paste it into source files, screenshots, or
   public messages.

## How `model_provider.py` uses the settings

`01-langgraph/code/model_provider.py` reads these environment variables when
`LLM_PROVIDER=ollama`:

| Variable | Purpose |
| --- | --- |
| `OLLAMA_BASE_URL` | Optional Ollama server address. Set this to your temporary HTTPS tunnel URL; if omitted, `ChatOllama` uses its local default. |
| `OLLAMA_MODEL` | Ollama model tag to request, such as `llama3.2` or `qwen2.5:7b`. Defaults to `llama3.2`. |
| `OLLAMA_NUM_CTX` | Optional context-window size. The provider converts it to an integer and passes it to `ChatOllama`. Use `4096` as a T4-friendly starting point; larger values and models can use substantially more VRAM. |

Set `LLM_PROVIDER` to `ollama`. No API key is needed for this Ollama setup.
The tunnel URL is only an endpoint, not a credential or an authorization
mechanism.

## Run the examples from your local PC

Clone the repository, install the LangGraph requirements, and run these
commands from the repository root. Install dependencies once:

```shell
python -m pip install -r 01-langgraph/code/requirements.txt
```

Replace the tunnel placeholder with the temporary URL from your own Colab
session. Do not commit the URL.

### Windows PowerShell

```powershell
$env:LLM_PROVIDER = "ollama"
$env:OLLAMA_BASE_URL = "https://<your-tunnel>.trycloudflare.com"
$env:OLLAMA_MODEL = "llama3.2"
$env:OLLAMA_NUM_CTX = "4096"

python .\01-langgraph\code\04_supervisor_agent_routing.py
python .\01-langgraph\code\06_fintech_parallel_underwriting.py
python .\01-langgraph\code\07_sre_incident_command_supervisor.py
python .\01-langgraph\code\08_claims_adjudication_subgraph.py
```

### macOS or Linux (Bash)

```bash
export LLM_PROVIDER="ollama"
export OLLAMA_BASE_URL="https://<your-tunnel>.trycloudflare.com"
export OLLAMA_MODEL="llama3.2"
export OLLAMA_NUM_CTX="4096"

python 01-langgraph/code/04_supervisor_agent_routing.py
python 01-langgraph/code/06_fintech_parallel_underwriting.py
python 01-langgraph/code/07_sre_incident_command_supervisor.py
python 01-langgraph/code/08_claims_adjudication_subgraph.py
```

Run one example at a time. To try the supervisor example with the vision/chat
model discussed below, change `OLLAMA_MODEL` to `qwen2.5vl:7b`; it is not the
recommended model for tool-calling examples.

## Key architect lesson: ungrounded 7B models can hallucinate

In one run of `04_supervisor_agent_routing.py` with `qwen2.5vl:7b`, the
researcher had no RAG corpus, search tool, or other trusted source. It
hallucinated that **Google ADK** meant “Android Development Kit” and described
**LangGraph** as generic NLP text analysis. This is an example of ungrounded
generation, not a guaranteed response from every run or model.

The script's supervisor controls which node runs; it does not make the
researcher factually grounded. A production system should provide evidence:
connect the researcher to a maintained RAG corpus, MCP resources/tools, or a
trusted search API, and require answers to cite or otherwise identify their
sources. Validate important output rather than treating fluent text as proof.

For recipes that call `bind_tools()`—`02_react_checkpointed_agent.py` and
`03_hitl_interrupt_gate.py`—use a model tag that supports Ollama tool calling,
such as `qwen2.5:7b` or `llama3.2`, and verify tool-call behavior with the
specific Ollama/model versions you install. The `06`, `07`, and `08` recipes
are better grounding exercises: they provide synthetic application signals,
incident logs, or deterministic code-pair checks as input. They are still
learning demos, not real underwriting, incident-response, or claims systems;
their model-generated summaries can still be wrong.

## Key architect lesson 2: grounded inputs still need deterministic compliance guardrails

In a run of `06_fintech_parallel_underwriting.py` with `qwen2.5vl:7b`, the
parallel fan-out executed as designed—`kyc_agent`, `credit_risk_agent`, and
`fraud_check_agent` ran in Superstep 1 and merged cleanly via `operator.add`
into `risk_reports`. However, `underwriter_decision_agent` weighed the positive
credit/KYC notes against the `HIGH RISK` fraud flag and output `APPROVE` while
simultaneously stating that the fraud flag needed further investigation.

**Takeaway:** Grounded inputs reduce factual hallucination, but they do **not**
guarantee policy compliance. Never leave hard safety or compliance gates to a
free-form LLM vote:
- Enforce mandatory business rules in deterministic Python code (for example,
  blocking `APPROVE` whenever any upstream check reports `HIGH RISK` or `FAIL`,
  and forcing `MANUAL_REVIEW` or an `interrupt()` human-approval gate).
- Use structured output (`Literal["APPROVE", "MANUAL_REVIEW", "REJECT"]`) so
  downstream routers inspect typed enums rather than parsing prose.

## Reported 9-script test matrix (`qwen2.5vl:7b` on Colab T4)

The following are reported results from a manual run against an ephemeral
Colab T4 Ollama tunnel (`OLLAMA_MODEL=qwen2.5vl:7b`,
`OLLAMA_NUM_CTX=4096`). All nine script entry points were attempted. Scripts
`02` and `03` failed at the tool-calling request; `03` did not reach its HITL
prompt. The `"y"` response was supplied to the `05` terminal HITL prompt.
These remote model outputs are observations from that run, not independently
reproduced in this review:

| Script | Execution Status | Observed Output & Architect Finding |
| :--- | :--- | :--- |
| `01_cyclic_state_graph.py` | **PASS** (no LLM) | Deterministic loop ran `v1` (`6/10`) → `v2` (`10/10`) and exited cleanly. |
| `02_react_checkpointed_agent.py` | **FAIL** (HTTP 400) | `qwen2.5vl:7b does not support tools` when `bind_tools()` was called. Use `qwen2.5:7b` or `llama3.2`. |
| `03_hitl_interrupt_gate.py` | **FAIL** (HTTP 400) | Same Ollama HTTP 400 tool-support error at `agent_node` before reaching `ToolNode`/`interrupt()`. |
| `04_supervisor_agent_routing.py` | **PASS** (routing) | Multi-agent loop completed, but ungrounded 7B model hallucinated Google ADK as "Android Development Kit". |
| `05_ecommerce_refund_triage_hitl.py` | **PASS** | Triage + policy check (`$180`, 8 days) → paused at `interrupt()` → resumed with `"y"` → simulated approval. |
| `06_fintech_parallel_underwriting.py` | **PASS** (graph) | Parallel fan-out merged all 3 reports, but LLM returned `APPROVE` despite `Fraud = HIGH RISK` (needs deterministic guardrail). |
| `07_sre_incident_command_supervisor.py` | **PASS** | `Command(goto=...)` supervisor routed all 4 agents cleanly; spotted DB pool exhaustion & unindexed query (suggested increasing `max_connections` + indexing rather than rollback—always review SRE runbooks). |
| `08_claims_adjudication_subgraph.py` | **PASS** | The deterministic subgraph audit reported the allowlisted code pair as `PASS`, a `$5000` Gold-plan cap, and `$950.00` eligible; the separate payout summary is model-generated. |
| `09_market_research_mapreduce_reflection.py` | **PASS** (graph) | `Send()` spawned 3 parallel analysts + critic approved in 1 revision, but ungrounded planner drifted from "agentic orchestration" to event brokers (`Apache Kafka`, `AWS EventBridge`, `Azure Event Grid`)—another case where allowed options or RAG must anchor the planner. |

**Key practical summary:**
- **7/9 script runs completed** on `qwen2.5vl:7b` (`01` and `04`–`09`); the completed model-based runs still had factual or policy-quality caveats noted above.
- In the reported run, **`02` and `03`** failed because Ollama returned HTTP 400 for the `tools` payload. Use a tool-calling-enabled tag such as `qwen2.5:7b` or `llama3.2`, and verify support for the exact model/runtime versions.
- **Architectural lesson:** `05` demonstrates deterministic eligibility checks plus human approval, and `08` demonstrates a deterministic audit gate with subgraph isolation. For `09`, constrain planner outputs to an allowed list or ground them with RAG; model knowledge alone can drift.

When finished, stop the `cloudflared` and Ollama processes and terminate the
Colab runtime so the temporary endpoint is no longer available.
