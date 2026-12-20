# Walkthrough: `04_sequential_crew_pipeline.py`

> **Code:** [`../code/04_sequential_crew_pipeline.py`](../code/04_sequential_crew_pipeline.py)

1. **`research_task` (`Researcher` Agent):** Outputs 3 bullet points comparing CrewAI vs. LangGraph vs. Google ADK.
2. **`write_task` (`Technical Writer` Agent, `context=[research_task]`):** Automatically receives `research_task` output and produces 1 beginner-friendly paragraph in `result.raw`.
