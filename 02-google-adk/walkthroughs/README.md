# 02-google-adk — Step-by-Step Code Walkthroughs

> Exact **Input → Event Stream → `session.state` Update → Output** trace for every runnable script in [`../code/`](../code/).

| Script | Walkthrough | Pattern Covered |
| :--- | :--- | :--- |
| [`01_cyclic_loop_agent.py`](../code/01_cyclic_loop_agent.py) | [01_cyclic_loop_agent.md](./01_cyclic_loop_agent.md) | `LoopAgent` + `BaseAgent` + `EventActions(escalate=True)` (no LLM) |
| [`02_tool_session_agent.py`](../code/02_tool_session_agent.py) | [02_tool_session_agent.md](./02_tool_session_agent.md) | `LlmAgent` tools + `InMemorySessionService` memory |
| [`03_hitl_confirmation_gate.py`](../code/03_hitl_confirmation_gate.py) | [03_hitl_confirmation_gate.md](./03_hitl_confirmation_gate.md) | `ToolContext` + `session.state` HITL pause & resume |
| [`04_coordinator_subagent_routing.py`](../code/04_coordinator_subagent_routing.py) | [04_coordinator_subagent_routing.md](./04_coordinator_subagent_routing.md) | `SequentialAgent` + `output_key` + `{var}` templating |
| [`05_ecommerce_refund_triage_hitl.py`](../code/05_ecommerce_refund_triage_hitl.md) | [05_ecommerce_refund_triage_hitl.md](./05_ecommerce_refund_triage_hitl.md) | E-Commerce triage → policy `BaseAgent` → refund HITL |
| [`06_fintech_parallel_underwriting.py`](../code/06_fintech_parallel_underwriting.md) | [06_fintech_parallel_underwriting.md](./06_fintech_parallel_underwriting.md) | FinTech `ParallelAgent` + deterministic compliance guardrail |
| [`07_sre_incident_command_supervisor.py`](../code/07_sre_incident_command_supervisor.md) | [07_sre_incident_command_supervisor.md](./07_sre_incident_command_supervisor.md) | SRE `SequentialAgent` pipeline sharing `session.state` |
| [`08_claims_adjudication_subagent.py`](../code/08_claims_adjudication_subagent.md) | [08_claims_adjudication_subagent.md](./08_claims_adjudication_subagent.md) | Nested `SequentialAgent` + `temp:` private state scope |
| [`09_market_research_parallel_loop.py`](../code/09_market_research_parallel_loop.md) | [09_market_research_parallel_loop.md](./09_market_research_parallel_loop.md) | `ParallelAgent` analysts + `LoopAgent` critic cycle |
