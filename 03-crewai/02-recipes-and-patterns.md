# 02 — CrewAI Recipes & Core Patterns

> Essential CrewAI patterns combining `Flow` determinism with `Crew` collaboration.

---

## Recipe 1: Cyclic Flow Refinement Loop (`@start` + `@router` + `@listen`)
**Pattern:** `Flow[DraftState]` routes between `writer_step` and `reviewer_step` until `quality_score >= 8` or `draft_version >= 3`.
- **Runnable file:** [`code/01_cyclic_flow_loop.py`](./code/01_cyclic_flow_loop.py)

```mermaid
flowchart LR
    START((START)) --> W["writer_step"]
    W --> R["reviewer_step"]
    R -->|"score < 8 & v < 3"| W
    R -->|"score >= 8 or v >= 3"| END((END))
```

---

## Recipe 2: Tool-Using Crew Agent (`@tool` from `crewai.tools`)
**Pattern:** Decorate plain Python functions with `@tool("Tool Name")` (including clear docstrings + type hints) and attach them to an `Agent(tools=[...])`.
- **Note on Ollama:** Tool calling requires a tool-capable model tag (`qwen2.5:7b` or `llama3.2`), not vision-only tags.
- **Runnable file:** [`code/02_tool_crew_agent.py`](./code/02_tool_crew_agent.py)

---

## Recipe 3: Human-in-the-Loop (HITL) Gate Inside a Flow
**Pattern:** CrewAI supports `Task(human_input=True)` for CLI review, **or** an explicit `Flow` `@router` pause before executing risky actions (safer for API/UI integration!).
- **Runnable file:** [`code/03_hitl_flow_gate.py`](./code/03_hitl_flow_gate.py)

---

## Recipe 4: Multi-Agent Sequential Crew (`Task(context=[...])`)
**Pattern:** Chain `Researcher` (`research_task`) → `Technical Writer` (`write_task` with `context=[research_task]`) inside `Crew(process=Process.sequential)`.
- **Runnable file:** [`code/04_sequential_crew_pipeline.py`](./code/04_sequential_crew_pipeline.py)

```mermaid
flowchart LR
    START((START)) --> RES["Researcher Agent<br/>(research_task)"]
    RES -->|"context=[research_task]"| WRI["Writer Agent<br/>(write_task)"]
    WRI --> END((END))
```
