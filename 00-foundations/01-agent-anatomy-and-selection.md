# 00 — Agentic Foundations & Framework Selection

> Before learning *any* framework syntax, master the underlying architecture. Every agentic framework is a different opinion on these same 6 layers.

---

## 1. The Autonomy Spectrum (Don't Over-Engineer!)

Always pick the **simplest** pattern that solves the problem reliably:

| Level | Pattern | Who Controls Flow? | Example |
| :--- | :--- | :--- | :--- |
| **1. Single LLM Call** | Prompt + structured output | Your code (1 call) | Classify support ticket, extract JSON from invoice |
| **2. Augmented LLM** | LLM + Tools / RAG / Memory | Your code (fixed steps) | Fetch docs → summarize with citations |
| **3. Deterministic Workflow** | Chained, parallel, or routed LLM steps | **Your code** decides branches | Triage router → Billing chain OR Tech chain |
| **4. Single Agent (ReAct)** | LLM decides *which* tools to call in a loop until done | **The LLM** decides loop steps | Research assistant searching, reading, and synthesizing |
| **5. Multi-Agent System** | Multiple specialized agents delegating or collaborating | **Coordinator / Graph / Handoff** | Planner + Researcher + Coder + Reviewer |

> **Architect Rule of Thumb:** Never build a 5-agent swarm when a 2-step deterministic workflow + 1 tool-calling agent will be faster, cheaper, and easier to debug.

---

## 2. The 6 Universal Building Blocks

Every framework (`LangGraph`, `Google ADK`, `Strands`, `Microsoft Agent Framework`, `OpenAI/Claude SDKs`) implements these same pillars:

1. **Execution Loop:** `Reason → Act (Tool Call) → Observe Result → Repeat` until a stop condition or `max_iterations` is hit.
2. **State & Reducers:** The data structure passed between steps (e.g., message history, scratchpad variables, user metadata).
3. **Memory (Short-Term vs. Long-Term):**
   - *Short-term:* Thread/session state within a conversation (checkpointed to RAM, SQLite, Redis, or Postgres).
   - *Long-term:* Cross-session facts, user preferences, or vector knowledge stores.
4. **Tools & Protocols:**
   - **Function Calling:** Model emits structured JSON arguments; your runtime executes the function safely.
   - **MCP (Model Context Protocol):** Standard *Agent ↔ Tool/Data* interface so one tool server works across frameworks.
   - **A2A (Agent2Agent):** Standard *Agent ↔ Agent* discovery and task delegation across different frameworks/clouds.
5. **Safety, Guardrails & HITL:**
   - Input/output validation, least-privilege tool permissions, sandboxed code execution, and **Human-in-the-Loop (HITL)** pauses before destructive actions.
6. **Observability & Evals:**
   - Distributed tracing (OpenTelemetry, LangSmith, Langfuse) + **Trajectory Evals** (did it take the right steps?) + **Final Response Evals**.

---

## 3. Framework Selection Playbook (Interview Gold)

Ask these 4 questions to pick the right framework:

1. **Do I need explicit, inspectable state transitions, loops, and pause/resume?**
   - **Yes** → **LangGraph** (graph-first, checkpointing, HITL).
2. **Am I standardizing on a specific cloud ecosystem?**
   - **Google Cloud (GCP)** → **Google ADK** (code-first, Workflow + LLM agents, native A2A/MCP, Vertex AI Agent Engine).
   - **AWS** → **AWS Strands Agents** + **Amazon Bedrock AgentCore** (microVM isolation, MCP Gateway).
   - **Azure / Microsoft 365** → **Microsoft Agent Framework** + **Azure AI Foundry** (.NET & Python, Entra ID).
3. **Do I want minimal abstractions close to the model API?**
   - **OpenAI Agents SDK** (handoffs + guardrails) or **Claude Agent SDK** (coding/bash/file harness) or **PydanticAI** (type-safe Python).
4. **Is my core challenge document-heavy RAG or fast team-role prototyping?**
   - **LlamaIndex Workflows** (RAG/data) or **CrewAI** (role-based crews + flows).
