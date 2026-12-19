# Walkthrough: `01_cyclic_loop_agent.py`

> **Code:** [`../code/01_cyclic_loop_agent.py`](../code/01_cyclic_loop_agent.py)  
> **LLM Required?** No (`$0`, 100% deterministic ADK `BaseAgent` + `LoopAgent`).

```mermaid
flowchart LR
    START((START)) --> W["WriterAgent"]
    W --> R["ReviewerAgent"]
    R -->|"escalate=False & iter < 3"| W
    R -->|"escalate=True"| END((END))
```

## Initial Session State (`create_session`)
```python
{
    "topic": "Why Google ADK separates Workflow and LLM agents",
    "draft_version": 0,
    "quality_score": 2,
    "history": ["Started ADK workflow"],
}
```

## Step-by-Step Trace
1. **Iteration 1 — `WriterAgent`:** Reads `draft_version=0`, yields `state_delta={"draft_version": 1, "history": [..., "Writer produced draft v1..."]}`.
2. **Iteration 1 — `ReviewerAgent`:** Computes `score = min(10, 2 + 4) = 6`. Since `6 < 8`, yields `EventActions(escalate=False, state_delta={"quality_score": 6, ...})`. `LoopAgent` continues!
3. **Iteration 2 — `WriterAgent`:** Increments `draft_version` to `2`.
4. **Iteration 2 — `ReviewerAgent`:** Computes `score = min(10, 6 + 4) = 10` (`>= 8`), yields `EventActions(escalate=True, state_delta={"quality_score": 10, ...})`. `LoopAgent` breaks immediately!

## Final Session State
`draft_version = 2`, `quality_score = 10`, and `history` has 5 audit items.
