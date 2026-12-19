# 02 — LangGraph Recipes & Production Patterns

> Copyable, battle-tested architectural patterns—and when to choose each one.

---

## Recipe 1: Deterministic Router (Cheapest & Most Predictable)
**Pattern:** One lightweight classifier/router step inspects the input and routes to specialized nodes via `add_conditional_edges`.
- **When to use:** Support triage (Billing vs. Technical vs. Sales), document classification pipelines, guardrail pre-checks.
- **Why it wins:** Avoids letting a free-roaming agent guess across 20 tools when 2–3 clear paths exist.

---

## Recipe 2: ReAct Tool-Calling Loop (`ToolNode` + `tools_condition`)
**Pattern:** An LLM node bound with `@tool` functions loops through `ToolNode` until no tool calls remain.
- **Key prebuilts:**
  - `ToolNode(tools)`: Automatically executes every tool call requested in the last `AIMessage` and returns `ToolMessage`s.
  - `tools_condition`: Built-in router—returns `"tools"` if `last_message.tool_calls` is non-empty, else `END`.
- **Runnable file:** [`code/02_react_checkpointed_agent.py`](./code/02_react_checkpointed_agent.py)

---

## Recipe 3: Multi-Turn Persistence & Thread Memory (`InMemorySaver`)
**Pattern:** Compile the graph with a **checkpointer** and pass `config={"configurable": {"thread_id": "user-123"}}`.
- **How it works:** After every superstep, LangGraph snapshots the full `State` keyed by `thread_id`.
- **Production swap:** Use `InMemorySaver` for local dev/learning; swap to `SqliteSaver` or `PostgresSaver` (from `langgraph-checkpoint-sqlite` / `langgraph-checkpoint-postgres`) in production without changing graph logic.

---

## Recipe 4: Human-in-the-Loop (HITL) with `interrupt()` & `Command`
**Pattern:** Pause execution inside a tool or node *before* executing an irreversible action (refunds, DB mutations, sending emails), inspect the payload, and resume only after human approval.

```python
from langgraph.types import interrupt, Command

@tool
def sensitive_action(amount: float) -> str:
    """Requires explicit human approval."""
    decision = interrupt({"question": f"Approve ${amount}?", "amount": amount})
    if decision.get("approved"):
        return f"Executed ${amount}"
    return "Cancelled by user."
```

**Resuming later:**
```python
graph.stream(Command(resume={"approved": True}), config, stream_mode="values")
```
- **Mandatory rule:** `interrupt()` **requires** a `checkpointer` at `.compile(checkpointer=...)` so the paused state can be saved and rehydrated.
- **Runnable file:** [`code/03_hitl_interrupt_gate.py`](./code/03_hitl_interrupt_gate.py)

---

## Recipe 5: Multi-Agent Supervisor & Specialist Sub-Agents
**Pattern:** A **Supervisor** node routes tasks to specialized worker nodes (`researcher`, `writer`, `reviewer`), each returning updates to shared state, until the Supervisor returns `FINISH` (`END`).
- **Two ways to implement:**
  1. **Routing via `add_conditional_edges`** (classic, explicit edges visible in graph visualization).
  2. **Routing via `Command(goto="worker", update={...})`** (node returns both a state update and the next destination dynamically).
- **When to split into Multi-Agent:** Only when a single agent hits **tool overload** (>10–15 tools), **prompt bloat** (conflicting personas), or **context isolation** needs (e.g., keeping noisy search results out of the final writer's context).
- **Runnable file:** [`code/04_supervisor_agent_routing.py`](./code/04_supervisor_agent_routing.py)

---

## Recipe Selection Table

| Problem | Pattern | Key LangGraph Feature |
| :--- | :--- | :--- |
| Fixed branching | Deterministic Router | `add_conditional_edges` |
| Dynamic tool use | ReAct Loop | `ToolNode` + `tools_condition` |
| Chat memory across turns | Checkpointed Thread | `InMemorySaver` / `PostgresSaver` + `thread_id` |
| Risky external actions | Human-in-the-Loop | `interrupt()` + `Command(resume=...)` |
| Complex multi-domain tasks | Supervisor / Subgraphs | Shared `State` + Specialist Nodes |
