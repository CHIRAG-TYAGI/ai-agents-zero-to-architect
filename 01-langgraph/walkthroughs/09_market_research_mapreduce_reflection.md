# Walkthrough: `09_market_research_mapreduce_reflection.py`

> **Code:** [`../code/09_market_research_mapreduce_reflection.py`](../code/09_market_research_mapreduce_reflection.py)<br>
> **Domain:** Model-knowledge-only strategy exercise (Dynamic `Send()` Map-Reduce + Critic Reflection Loop); no live research or source verification.

```mermaid
flowchart TD
    START((START)) --> PL["planner_agent"]
    PL -->|"Send x 3 targets"| CA["competitor_analyst_agent (parallel)"]
    CA --> SW["strategy_writer_agent"]
    SW --> CR["critic_agent"]
    CR -->|"approved == False"| SW
    CR -->|"approved or revision limit reached"| END((END))
```

## Initial Input (`ResearchState`)

```python
{
    "market_question": "Which agentic orchestration stack should an enterprise FinTech startup adopt?",
    "targets": [],
    "analyst_findings": [],
    "strategy_brief": "",
    "critic_feedback": "",
    "revision_count": 0,
    "approved": False,
}
```

---

## Step-by-Step Execution

### Step 1 — `planner_agent`
- **Reads:** `market_question`.
- **What happens:** LLM returns 3 comma-separated frameworks/targets (fallback: `["LangGraph", "Google ADK", "AWS Strands"]`).
- **Output:** `{"targets": ["LangGraph", "Google ADK", "AWS Strands"]}` *(example targets)*

### Step 2 — Dynamic Map (`fan_out_analysts` via `Send`)
- **What happens:** Returns `[Send("competitor_analyst_agent", {"market_question": ..., "target": t}) for t in state["targets"]]` — spawning **3 parallel `competitor_analyst_agent` executions** in one superstep!
- **Each Analyst Output:**
  `{"analyst_findings": ["### <Target>\n<1 strength + 1 trade-off>"]}`
- **Reduce:** `Annotated[list[str], operator.add]` merges all 3 findings into `state["analyst_findings"]`.

### Step 3 — `strategy_writer_agent` (Revision 1)
- **Reads:** All 3 items in `analyst_findings`, `critic_feedback=""`, `revision_count=0`.
- **Output:** `{"strategy_brief": "<1-paragraph executive recommendation>", "revision_count": 1}`

### Step 4 — `critic_agent` (Check 1)
- **Reads:** `revision_count=1` (`< 2`), `strategy_brief`.
- **What happens:** LLM reviews brief and starts response with `APPROVE ...` or `REVISE ...`.
  - If `REVISE ...` and fewer than 2 drafts exist → `approved=False` → `route_after_critic` loops back to `strategy_writer_agent`.
  - After the second draft, an `APPROVE` ends successfully. If the critic still says `REVISE`, the graph ends with `approved=False` so a person can review it; reaching the limit does not count as approval.
