# Walkthrough: `03_hitl_interrupt_gate.py`

> **Code:** [`../code/03_hitl_interrupt_gate.py`](../code/03_hitl_interrupt_gate.py)<br>
> **Pattern:** Human-in-the-Loop Pause & Resume (`interrupt()` + `Command(resume=...)`). The tool returns a simulated result; it does not send an actual alert.

```mermaid
flowchart LR
    START((START)) --> A["agent_node"]
    A -->|"tool_call"| T["ToolNode: send_production_alert"]
    T -->|"interrupt()"| P(["Paused: Checkpointer saves state"])
    P -->|"Command(resume={'approved': y/n})"| T
    T --> A
    A -->|"done"| END((END))
```

---

## Phase 1 — Initial Input (`thread_id = "hitl-demo-1"`)

```python
{"messages": [("user", "Send a production alert to ops-oncall saying 'Database latency spiked'.")]}
```

### Step 1 — `agent_node`
- **Input:** User `HumanMessage`.
- **Output:** `{"messages": [AIMessage(tool_calls=[send_production_alert(channel="ops-oncall", message="Database latency spiked")])]}`
- **`tools_condition`:** Routes to `"tools"`.

### Step 2 — `ToolNode` (`send_production_alert`) → **PAUSES!**
- **Input:** `channel="ops-oncall"`, `message="Database latency spiked"`.
- **What happens:** Hits `interrupt({...})` **before** sending anything.
- **Pause Output:** LangGraph halts execution, saves the checkpoint in `InMemorySaver`, and exposes the interrupt payload via `graph.get_state(config).tasks[0].interrupts[0].value`:
  ```python
  {
      "action": "send_production_alert",
      "channel": "ops-oncall",
      "message": "Database latency spiked",
      "question": "Approve sending alert to #ops-oncall: 'Database latency spiked'?",
  }
  ```

---

## Phase 2 — Human Decision & Resume

Terminal prompts the user: `Approve this action? (y/n):`. Suppose the user enters `y` (`answer = True`).
Caller resumes with:
```python
graph.stream(Command(resume={"approved": True}), config=config, stream_mode="values")
```

### Step 3 — `ToolNode` replays and resumes `send_production_alert`
- **What happens:** `interrupt(...)` immediately returns `{"approved": True}`. The tool executes its `if human_decision.get("approved"):` branch.
- **Output:** `{"messages": [ToolMessage("SIMULATED: alert approved for #ops-oncall: Database latency spiked")]}`
- This is a demo string only; no Slack or alerting service is connected.
- *(If user entered `n`, it returns a simulated cancellation string.)*

### Step 4 — `agent_node` → `END`
- **Input:** Full history including the `ToolMessage`.
- **Output:** The model should describe the simulated result; no alert was sent.
