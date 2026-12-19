# 01-langgraph — Step-by-Step Code Walkthroughs

> Exact **Input → Processing → State Update → Output** trace for every runnable script in [`../code/`](../code/).

| Script | Walkthrough | Pattern Covered |
| :--- | :--- | :--- |
| [`01_cyclic_state_graph.py`](../code/01_cyclic_state_graph.py) | [01_cyclic_state_graph.md](./01_cyclic_state_graph.md) | Cyclic `StateGraph` + `operator.add` reducer (no LLM) |
| [`02_react_checkpointed_agent.py`](../code/02_react_checkpointed_agent.py) | [02_react_checkpointed_agent.md](./02_react_checkpointed_agent.md) | ReAct `ToolNode` loop + `InMemorySaver` thread memory |
| [`03_hitl_interrupt_gate.py`](../code/03_hitl_interrupt_gate.py) | [03_hitl_interrupt_gate.md](./03_hitl_interrupt_gate.md) | Human-in-the-Loop `interrupt()` + `Command(resume=...)` |
| [`04_supervisor_agent_routing.py`](../code/04_supervisor_agent_routing.py) | [04_supervisor_agent_routing.md](./04_supervisor_agent_routing.md) | Multi-agent Supervisor routing (`researcher` & `writer`) |
| [`05_ecommerce_refund_triage_hitl.py`](../code/05_ecommerce_refund_triage_hitl.py) | [05_ecommerce_refund_triage_hitl.md](./05_ecommerce_refund_triage_hitl.md) | E-Commerce 3-agent triage, policy check & refund HITL |
| [`06_fintech_parallel_underwriting.py`](../code/06_fintech_parallel_underwriting.py) | [06_fintech_parallel_underwriting.md](./06_fintech_parallel_underwriting.md) | FinTech 4-agent parallel fan-out / fan-in superstep |
| [`07_sre_incident_command_supervisor.py`](../code/07_sre_incident_command_supervisor.py) | [07_sre_incident_command_supervisor.md](./07_sre_incident_command_supervisor.md) | SRE 4-agent dynamic `Command(goto=...)` supervisor |
| [`08_claims_adjudication_subgraph.py`](../code/08_claims_adjudication_subgraph.py) | [08_claims_adjudication_subgraph.md](./08_claims_adjudication_subgraph.md) | Insurance claims parent + private-state Subgraph |
| [`09_market_research_mapreduce_reflection.py`](../code/09_market_research_mapreduce_reflection.py) | [09_market_research_mapreduce_reflection.md](./09_market_research_mapreduce_reflection.md) | Dynamic `Send()` map-reduce + critic reflection cycle |
