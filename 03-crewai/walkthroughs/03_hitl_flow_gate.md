# Walkthrough: `03_hitl_flow_gate.py`

> **Code:** [`../code/03_hitl_flow_gate.py`](../code/03_hitl_flow_gate.py)

1. **`@start draft_alert_with_crew`:** SRE `Agent` drafts a 1-sentence alert for `#ops-oncall` saved in `self.state.drafted_alert`.
2. **`@router human_approval_gate`:** Prints draft and asks terminal `Approve sending alert? (y/n):`.
3. **`@listen("send_alert")` / `@listen("cancel_alert")`:** Executes simulated send or cancellation cleanly based on human input.
