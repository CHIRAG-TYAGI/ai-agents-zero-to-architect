# Walkthrough: `02_react_checkpointed_agent.py`

> **Code:** [`../code/02_react_checkpointed_agent.py`](../code/02_react_checkpointed_agent.py)<br>
> **Pattern:** ReAct Tool Loop (`ToolNode` + `tools_condition`) + `InMemorySaver` Thread Persistence.

```mermaid
flowchart LR
    START((START)) --> A["agent_node (LLM)"]
    A -->|"has tool_calls"| T["ToolNode (multiply, lookup_framework_tip)"]
    T --> A
    A -->|"no tool_calls"| END((END))
```

---

## Turn 1 — Initial Input (`thread_id = "study-session-1"`)

```python
{"messages": [("user", "Multiply 12 by 7, and give me a tip on langgraph.")]}
```

### Step 1 — `agent_node`
- **Input:** `[HumanMessage("Multiply 12 by 7, and give me a tip on langgraph.")]`
- **What happens:** The LLM sees tools `[multiply, lookup_framework_tip]` bound to it and decides it needs both tools before answering.
- **Output (partial update):**
  `{"messages": [AIMessage(tool_calls=[multiply(a=12, b=7), lookup_framework_tip(framework="langgraph")])]}`
- **`tools_condition`:** Detects `tool_calls` on the last `AIMessage` → routes to `"tools"`.

### Step 2 — `ToolNode`
- **Input:** Last `AIMessage` containing the 2 tool calls.
- **What happens:** Executes Python functions `multiply(12, 7)` → `84.0` and `lookup_framework_tip("langgraph")`.
- **Output:**
  ```python
  {
      "messages": [
          ToolMessage(content="84.0", name="multiply"),
          ToolMessage(content="Use LangGraph for cyclic state machines, checkpointing, and HITL.", name="lookup_framework_tip"),
      ]
  }
  ```
- **Edge `tools → agent`:** Returns control to `agent_node` with all 4 messages in `state["messages"]`.

### Step 3 — `agent_node` (Final synthesis for Turn 1)
- **Input:** `[HumanMessage, AIMessage(tool_calls), ToolMessage(84.0), ToolMessage(tip)]`
- **Output:** `{"messages": [AIMessage("12 × 7 = 84. Tip: Use LangGraph for cyclic state machines, checkpointing, and HITL.") ]}` *(example LLM wording)*
- **`tools_condition`:** No `tool_calls` → routes to `END`. `InMemorySaver` saves all 5 messages under `"study-session-1"`.

---

## Turn 2 — Follow-Up Input (Same `thread_id = "study-session-1"`)

```python
{"messages": [("user", "What number did we just calculate, and which framework was the tip for?")]}
```

### Step 4 — `agent_node` (Memory Hydrated!)
- **What happens:** Before running `agent_node`, `InMemorySaver` loads the 5 saved messages from Turn 1 and `add_messages` appends the new `HumanMessage` (6 messages total).
- **Output:** `{"messages": [AIMessage("We calculated 84, and the tip was for LangGraph.") ]}` *(no tool call needed)*
- **`tools_condition`:** No `tool_calls` → routes to `END`.
