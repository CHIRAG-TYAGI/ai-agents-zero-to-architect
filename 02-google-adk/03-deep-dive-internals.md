# 03 — Google ADK Deep-Dive Internals

> How ADK's event-driven `Runner`, scoped `session.state`, `ToolContext`, callbacks, and open protocols (`MCP` / `A2A`) work under the hood.

---

## 1. Event-Driven AsyncGenerator Runtime

In ADK, every agent—whether `LlmAgent`, `SequentialAgent`, `ParallelAgent`, `LoopAgent`, or a custom `BaseAgent`—implements:
```python
async def _run_async_impl(self, context: InvocationContext) -> AsyncGenerator[Event, None]
```

Execution works like an **event bus**:
1. The `Runner` invokes the root agent with an `InvocationContext` carrying the active `Session`.
2. Whenever an agent produces a message, tool call, tool response, or state mutation, it **yields an `Event`**.
3. `EventActions(state_delta=..., escalate=..., transfer_to_agent=...)` drives side effects atomically:
   - `state_delta`: Updates `session.state` cleanly before the next sub-agent executes.
   - `escalate=True`: Exits the enclosing `LoopAgent` (or bubbles up).
   - `transfer_to_agent="billing_agent"`: Dynamically hands off control between `LlmAgent` peers.

---

## 2. Scoped `session.state` Prefixes (Crucial for Production)

ADK supports key prefixes inside `session.state` so you can separate lifetimes cleanly without writing custom storage logic:

| Prefix | Lifetime & Scope | Example |
| :--- | :--- | :--- |
| *(none)* | Current session only | `state["research_notes"]` |
| `user:` | Persists across **all sessions** for that `user_id` | `state["user:preferred_language"]` |
| `app:` | Global shared state across **all users** of `app_name` | `state["app:refund_threshold"]` |
| `temp:` | Scratchpad for the **current invocation only** (not persisted) | `state["temp:raw_sql_rows"]` |

---

## 3. `ToolContext` vs. `InvocationContext`

* **`InvocationContext` (inside `BaseAgent._run_async_impl`):** Full read/write access to `context.session.state`, `context.invocation_id`, and event yielding.
* **`ToolContext` (injected into Python tool functions):** Add `tool_context: ToolContext` as a parameter in any tool function—ADK injects it automatically (and hides it from the LLM's tool JSON schema!). Inside the tool you can read/write `tool_context.state` and set `tool_context.actions.escalate = True`.

---

## 4. Guardrails via Callbacks & `BaseAgent`

ADK provides deterministic hooks before/after LLM and tool calls:
- **`before_model_callback` / `after_model_callback`:** Redact PII, enforce token/prompt budgets, or short-circuit blocked inputs without hitting the LLM.
- **`before_tool_callback` / `after_tool_callback`:** Validate permissions, enforce rate limits, or inject auth headers before a tool runs.
- **Deterministic `BaseAgent` gates:** Just like in LangGraph, never trust an LLM to enforce hard compliance thresholds (`amount > 100` or `Fraud == HIGH RISK`)—place those checks inside `BaseAgent` or Python tools.

---

## 5. Open Standards & Production Deployment

* **MCP (Model Context Protocol):** Attach external MCP tool servers directly to `LlmAgent` tools (`MCPToolset`) so tools are shared across ADK, LangGraph, and Claude.
* **A2A (Agent2Agent):** Expose an ADK agent via an Agent Card so remote agents (even non-ADK agents) can discover and delegate tasks over HTTP.
* **Observability:** Built-in OpenTelemetry spans for every agent, LLM call, and tool invocation; local inspection via `adk web` playground.
* **Session Persistence:** Swap `InMemorySessionService` for `DatabaseSessionService` (SQLite/Postgres) or `VertexAiSessionService` in production without rewriting agent logic.

---

## 6. Common Failure Modes (& Fixes)

1. **Forgetting `output_key` or `{var}` mismatch:** If an `LlmAgent` doesn't set `output_key`, downstream `{var}` templating fails with a missing state key error. Always initialize defaults in `create_session(..., state={...})` or set explicit `output_key`s.
2. **Using non-tool Ollama models (`qwen2.5vl:7b`) with `tools=[...]`:** Ollama returns HTTP 400 (`does not support tools`). Use `qwen2.5:7b` / `llama3.2` or Gemini for tool-calling agents.
3. **Unbounded `LoopAgent`:** Always set a realistic `max_iterations` alongside `EventActions(escalate=True)` so a flawed critic never loops indefinitely.
4. **Sequential vs. Parallel State Collisions:** Inside `ParallelAgent`, ensure sibling sub-agents write to **distinct `output_key`s** (e.g., `kyc_report`, `credit_report`, `fraud_report`) so parallel writes never overwrite one another.
