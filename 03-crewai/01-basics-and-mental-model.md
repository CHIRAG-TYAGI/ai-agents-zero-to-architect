# 01 — CrewAI Basics & Mental Model

> Role-based multi-agent **Crews** (`Agent`, `Task`, `Crew`) paired with event-driven **Flows** (`Flow`, `@start`, `@listen`, `@router`) for production control.

---

## 1. CrewAI vs. LangGraph vs. Google ADK

| Concept | **LangGraph (`01-langgraph/`)** | **Google ADK (`02-google-adk/`)** | **CrewAI (`03-crewai/`)** |
| :--- | :--- | :--- | :--- |
| **Core Metaphor** | Stateful cyclic graph | Composable `LlmAgent` + `Workflow` Agents | Role-playing `Crew`s inside `Flow`s |
| **Deterministic Backbone** | `StateGraph` edges & routers | `SequentialAgent`, `ParallelAgent`, `LoopAgent`, `BaseAgent` | `Flow` (`@start`, `@listen`, `@router`, `and_`, `or_`) |
| **Agent Definition** | Python node calling LLM | `LlmAgent(instruction, tools, output_key)` | `Agent(role, goal, backstory, llm, tools)` |
| **State Model** | `TypedDict` + Reducers | `session.state` + prefixes (`temp:`, `user:`) | Pydantic `BaseModel` (`self.state`) or `dict` |
| **Best Strength** | Arbitrary cycles, checkpointing, HITL | Clean Workflow/LLM split + A2A/MCP | Rapid team-role modeling + `Flow` control |

---

## 2. The Two Layers of CrewAI

1. **`Crew` (Autonomous / Role-Based Team):**
   - **`Agent`:** Defined by `role`, `goal`, `backstory`, `llm`, and `tools`.
   - **`Task`:** Defined by `description`, `expected_output`, `agent`, and optional `context=[prev_task]`.
   - **`Crew`:** Orchestrates agents via `Process.sequential` (assembly line) or `Process.hierarchical` (manager agent delegating dynamically).
2. **`Flow` (Event-Driven Production Backbone):**
   - **`@start()`:** Entry point(s)—multiple `@start()` methods run in parallel!
   - **`@listen(...)`:** Fires when upstream step(s) or router labels emit; supports `and_(a, b)` (fan-in) and `or_(a, b)`.
   - **`@router(...)`:** Inspects `self.state` deterministically and returns a route string (`"approve_path"`, `"revise_path"`).

> **Architect Rule:** Never dump an entire banking or compliance pipeline into one unconstrained `Crew`. Put deterministic validation, math, and policy gates inside **`Flow`**, and call small focused **`Crew`s** only where reasoning/writing is needed.

---

## 3. Zero-Cost Check (No API Key Required!)
Run [`code/01_cyclic_flow_loop.py`](./code/01_cyclic_flow_loop.py) to see `Flow[DraftState]`, `@start`, `@router`, and `@listen` execute locally with **zero LLM calls**.
