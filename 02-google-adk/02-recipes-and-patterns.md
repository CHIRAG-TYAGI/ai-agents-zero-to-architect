# 02 — Google ADK Recipes & Core Patterns

> Core architectural patterns in Google ADK—with Mermaid diagrams and runnable Python scripts.

---

## Recipe 1: Deterministic Loop (`LoopAgent` + `BaseAgent` Escalate)
**Pattern:** Pair a worker `BaseAgent` (or `LlmAgent`) with a quality-checker `BaseAgent` inside `LoopAgent(max_iterations=3)`. When the target score passes, yield `EventActions(escalate=True)` to exit early.
- **When to use:** Self-critique loops, retry-until-valid extraction, iterative draft refinement.
- **Runnable file:** [`code/01_cyclic_loop_agent.py`](./code/01_cyclic_loop_agent.py)

```mermaid
flowchart LR
    START((START)) --> W["WriterAgent"]
    W --> R["ReviewerAgent"]
    R -->|"escalate=False & iter < 3"| W
    R -->|"escalate=True or max_iterations"| END((END))
```

---

## Recipe 2: Tool-Calling Agent + Multi-Turn Session Memory
**Pattern:** Pass plain Python functions (with type hints and docstrings) in `LlmAgent(tools=[...])` and persist turns inside `InMemorySessionService` keyed by `(app_name, user_id, session_id)`.
- **Note on Ollama models:** Tool calling requires a tool-capable Ollama model tag (`qwen2.5:7b` or `llama3.2`), or `LLM_PROVIDER=gemini` (`gemini-2.5-flash`).
- **Runnable file:** [`code/02_tool_session_agent.py`](./code/02_tool_session_agent.py)

---

## Recipe 3: Human-in-the-Loop (HITL) Approval Gate
**Pattern:** Before executing a sensitive action (e.g., production alerts or high-value refunds), a tool inspects `tool_context.state["approved"]`. If not yet approved, it saves pending action details into `tool_context.state`, signals escalation, pauses for human approval, and completes on the resumed turn.
- **Runnable file:** [`code/03_hitl_confirmation_gate.py`](./code/03_hitl_confirmation_gate.py)

---

## Recipe 4: Coordinator & `SequentialAgent` State Pipeline (`output_key` + `{var}`)
**Pattern:** Chain `researcher_agent` (`output_key="research_notes"`) → `writer_agent` (whose `instruction` references `{research_notes}`) inside a `SequentialAgent`.
- **Why it wins:** Zero LLM tokens wasted on deciding "who goes next"—deterministic orchestration passes structured state cleanly between specialists.
- **Runnable file:** [`code/04_coordinator_subagent_routing.py`](./code/04_coordinator_subagent_routing.py)

```mermaid
flowchart LR
    START((START)) --> R["researcher_agent<br/>(output_key='research_notes')"]
    R -->|"session.state['research_notes']"| W["writer_agent<br/>(reads {research_notes})"]
    W --> END((END))
```
