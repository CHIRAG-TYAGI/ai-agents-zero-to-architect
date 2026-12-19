# Walkthrough: `07_sre_incident_command_supervisor.py`

> **Code:** [`../code/07_sre_incident_command_supervisor.py`](../code/07_sre_incident_command_supervisor.py)  
> **Domain:** SaaS DevOps / SRE Incident Response (`SequentialAgent` state pipeline).

## Initial Input
`502 Bad Gateway spike on checkout-api (us-east-1)` + DB `pool_exhausted` and `deploy-v2.14.0` logs.

## Step-by-Step Trace
1. **`log_investigator_agent`:** Extracts root cause from alert/logs → saves to `state["root_cause"]`.
2. **`runbook_agent`:** Injects `{root_cause}` into instruction → outputs 3 mitigation steps → saves to `state["mitigation_plan"]`.
3. **`comms_agent`:** Injects `{root_cause}` and `{mitigation_plan}` → drafts 2-sentence public status update → saves to `state["status_update"]`.
