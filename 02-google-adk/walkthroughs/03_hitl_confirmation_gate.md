# Walkthrough: `03_hitl_confirmation_gate.py`

> **Code:** [`../code/03_hitl_confirmation_gate.py`](../code/03_hitl_confirmation_gate.py)  
> **Pattern:** `ToolContext` + `session.state` Two-Phase HITL Approval.

## Phase 1 — Initial Run
- **Input:** `"Send a production alert to ops-oncall saying 'Database latency spiked'."`
- **Step 1 (`OpsAlertAgent`):** Calls `send_production_alert(channel="ops-oncall", message="Database latency spiked", tool_context=...)`.
- **Step 2 (`ToolContext` Check):** `tool_context.state.get("approved")` is `None` → stores `pending_alert` in `tool_context.state`, sets `tool_context.actions.escalate = True`, and returns `{"status": "PAUSED_FOR_APPROVAL", ...}`.

## Phase 2 — Human Decision & Resume
- Terminal asks `Approve this action? (y/n):`.
- Caller updates `session.state["approved"] = True` (or `False`) and invokes `runner.run_async(...)` again with `"Resume and finalize..."`.
- Tool reads `tool_context.state["approved"]` and returns `SIMULATED: Sent alert to #ops-oncall...` (or `CANCELLED`).
