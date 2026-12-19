# Walkthrough: `02_tool_session_agent.py`

> **Code:** [`../code/02_tool_session_agent.py`](../code/02_tool_session_agent.py)  
> **Pattern:** `LlmAgent(tools=[...])` + `InMemorySessionService` Turn Memory.

## Turn 1 — Input
`types.Content(role="user", parts=[types.Part(text="Multiply 12 by 7, and give me a tip on adk.")])`
1. `StudyAssistant` (`LlmAgent`) emits tool calls for `multiply(12, 7)` and `lookup_framework_tip("adk")`.
2. ADK executes both Python functions (`84.0` and ADK tip) and returns results to the model.
3. Model yields final response (`is_final_response() == True`) summarizing `84` and the ADK tip.
4. `InMemorySessionService` stores all events under `session_id="study_session_1"`.

## Turn 2 — Input (Same `session_id`)
`"What number did we just calculate, and which framework was the tip for?"`
1. `Runner` loads Turn 1 history from `InMemorySessionService`.
2. `StudyAssistant` answers `"84"` and `"Google ADK"` from session memory without calling any tools.
