# 01 — Google ADK Basics & Mental Model

> Code-first, model-agnostic multi-agent framework from Google—separating **reasoning** (`LlmAgent`), **deterministic orchestration** (`SequentialAgent`, `ParallelAgent`, `LoopAgent`), and **custom control** (`BaseAgent`).

---

## 1. Google ADK vs. LangGraph (Mental Model)

| Concept | **LangGraph (`01-langgraph/`)** | **Google ADK (`02-google-adk/`)** |
| :--- | :--- | :--- |
| **Core Abstraction** | Explicit `StateGraph` (`Nodes` + `Edges`) | Hierarchical Agents (`LlmAgent`, `Workflow` Agents, `BaseAgent`) |
| **Shared State** | TypedDict `State` + `Annotated` reducers | `session.state` dict + `output_key` + `{var}` prompt templating |
| **Loops & Cycles** | Conditional edges looping back to nodes | `LoopAgent(max_iterations=N)` + `EventActions(escalate=True)` |
| **Parallel Execution** | Multiple edges from a node / `Send()` | `ParallelAgent(sub_agents=[...])` |
| **Runtime Engine** | Compiled graph (`.invoke()` / `.stream()`) | `Runner` + `SessionService` (`run_async()` yielding `Event`s) |
| **Protocols** | MCP via adapters | Native **MCP**, **A2A** (Agent2Agent), and **OpenTelemetry** |

---

## 2. The 3 Core Agent Building Blocks

1. **`LlmAgent` (Reasoning & Tools):**
   - Uses an LLM (Gemini natively, or Ollama/OpenAI/Claude via `LiteLlm`) with `instruction`, `tools`, `sub_agents`, and `output_key`.
   - When `output_key="research_notes"` is set, ADK automatically writes that agent's final response into `session.state["research_notes"]`!
   - Downstream agents can inject it directly in their `instruction` using `{research_notes}`.
2. **Workflow Agents (Deterministic — Zero Extra LLM Routing Cost):**
   - **`SequentialAgent`:** Runs `sub_agents` one after another in order (`A → B → C`).
   - **`ParallelAgent`:** Runs `sub_agents` concurrently and merges their events/state keys.
   - **`LoopAgent`:** Repeats `sub_agents` until `max_iterations` is reached OR any agent emits `EventActions(escalate=True)`.
3. **`BaseAgent` (Custom Deterministic / Code Logic):**
   - Subclass `BaseAgent` and override `_run_async_impl(self, context: InvocationContext)` for pure Python business rules, database lookups, or loop exit checks without calling an LLM.

---

## 3. Runtime Execution Flow (`Runner` + `SessionService`)

```mermaid
flowchart LR
    U["User Input (types.Content)"] --> R["Runner"]
    R <--> S["SessionService (session.state + history)"]
    R --> A["Root Agent (LlmAgent / Workflow / BaseAgent)"]
    A -->|"yields Event stream"| R
```

1. **Create Session:** `await session_service.create_session(app_name=..., user_id=..., session_id=...)`
2. **Run Async:** `runner.run_async(user_id=..., session_id=..., new_message=...)`
3. **Consume Events:** Iterate `async for event in ...` and check `event.is_final_response()`.

---

## 4. Zero-Cost Check (No API Key Required!)
Run [`code/01_cyclic_loop_agent.py`](./code/01_cyclic_loop_agent.py) to see `BaseAgent`, `LoopAgent`, `InvocationContext`, and `EventActions(escalate=True)` run locally with **zero LLM calls**.
