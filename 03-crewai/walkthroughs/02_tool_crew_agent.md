# Walkthrough: `02_tool_crew_agent.py`

> **Code:** [`../code/02_tool_crew_agent.py`](../code/02_tool_crew_agent.py)

1. **Input Task:** `"Multiply 12 by 7 using Multiply Numbers, and fetch a tip on crewai using Framework Tip Lookup."`
2. **Execution:** `Agent` calls `@tool("Multiply Numbers")` (`84.0`) and `@tool("Framework Tip Lookup")` (`crewai` tip), then synthesizes a 2-sentence final answer in `result.raw`.
