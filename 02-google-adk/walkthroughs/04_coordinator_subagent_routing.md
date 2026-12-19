# Walkthrough: `04_coordinator_subagent_routing.py`

> **Code:** [`../code/04_coordinator_subagent_routing.py`](../code/04_coordinator_subagent_routing.py)  
> **Pattern:** `SequentialAgent` + `output_key` + `{var}` Templating.

## Initial Input
`"When should a team choose LangGraph vs Google ADK?"`

## Step-by-Step Trace
1. **`researcher_agent` (`LlmAgent`):** Produces 3 bullet points. Because `output_key="research_notes"` is set, ADK writes them directly into `session.state["research_notes"]`.
2. **`writer_agent` (`LlmAgent`):** ADK automatically substitutes `{research_notes}` inside `writer_agent.instruction` with the saved string from Step 1, generates 1 beginner-friendly paragraph, and saves it to `session.state["final_draft"]`.

## Final Output
Prints `session.state["research_notes"]` and `session.state["final_draft"]`.
