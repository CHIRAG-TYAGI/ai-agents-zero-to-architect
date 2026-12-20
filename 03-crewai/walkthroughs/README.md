# 03-crewai — Step-by-Step Code Walkthroughs

> Exact **Input → Flow Step / Crew Task → State Update → Output** trace for every script in [`../code/`](../code/).

| Script | Walkthrough | Pattern Covered |
| :--- | :--- | :--- |
| [`01_cyclic_flow_loop.py`](../code/01_cyclic_flow_loop.py) | [01_cyclic_flow_loop.md](./01_cyclic_flow_loop.md) | `Flow[DraftState]` + `@start`, `@router`, `@listen` (no LLM) |
| [`02_tool_crew_agent.py`](../code/02_tool_crew_agent.py) | [02_tool_crew_agent.md](./02_tool_crew_agent.md) | `@tool` decorator + `Agent` + `Crew` |
| [`03_hitl_flow_gate.py`](../code/03_hitl_flow_gate.py) | [03_hitl_flow_gate.md](./03_hitl_flow_gate.md) | `Flow` `@router` HITL approval gate |
| [`04_sequential_crew_pipeline.py`](../code/04_sequential_crew_pipeline.py) | [04_sequential_crew_pipeline.md](./04_sequential_crew_pipeline.md) | `Process.sequential` + `Task(context=[...])` |
| [`05_ecommerce_refund_triage_hitl.py`](../code/05_ecommerce_refund_triage_hitl.md) | [05_ecommerce_refund_triage_hitl.md](./05_ecommerce_refund_triage_hitl.md) | E-Commerce `Flow` + `Crew` triage + refund HITL |
| [`06_fintech_parallel_underwriting.py`](../code/06_fintech_parallel_underwriting.md) | [06_fintech_parallel_underwriting.md](./06_fintech_parallel_underwriting.md) | Parallel `@start()` + `and_()` + Guardrail |
| [`07_sre_incident_crew_flow.py`](../code/07_sre_incident_crew_flow.md) | [07_sre_incident_crew_flow.md](./07_sre_incident_crew_flow.md) | 3-Agent SRE `Sequential` Crew |
| [`08_claims_adjudication_subflow.py`](../code/08_claims_adjudication_subflow.md) | [08_claims_adjudication_subflow.md](./08_claims_adjudication_subflow.md) | `Flow` + Isolated Audit `Crew` + Payout `Crew` |
| [`09_market_research_parallel_loop.py`](../code/09_market_research_parallel_loop.md) | [09_market_research_parallel_loop.md](./09_market_research_parallel_loop.md) | Parallel `@start()` Analysts + `@router` Critique Loop |
