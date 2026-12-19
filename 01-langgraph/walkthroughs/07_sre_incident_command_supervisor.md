# Walkthrough: `07_sre_incident_command_supervisor.py`

> **Code:** [`../code/07_sre_incident_command_supervisor.py`](../code/07_sre_incident_command_supervisor.py)<br>
> **Domain:** Synthetic SaaS DevOps / SRE incident workflow; the `Command` supervisor follows a fixed analysis -> runbook -> communications sequence.

```mermaid
flowchart TD
    START((START)) --> SUP["supervisor_agent"]
    SUP -->|"root_cause empty"| LOG["log_investigator_agent"]
    SUP -->|"mitigation_plan empty"| RB["runbook_agent"]
    SUP -->|"status_update empty"| COM["comms_agent"]
    LOG -->|"Command(goto='supervisor_agent')"| SUP
    RB -->|"Command(goto='supervisor_agent')"| SUP
    COM -->|"Command(goto='supervisor_agent')"| SUP
    SUP -->|"all populated -> END"| END((END))
```

## Initial Input (`START`)

```python
{
    "alert_summary": "502 Bad Gateway spike on checkout-api (us-east-1)",
    "raw_logs": "ERROR pool_exhausted: max_connections=100 reached on primary-db\nWARN deploy-v2.14.0 started 4m ago (added unindexed query on orders.customer_email)",
    "root_cause": "",
    "mitigation_plan": "",
    "status_update": "",
}
```

---

## Step-by-Step Execution

### Step 1 — `supervisor_agent` (Turn 1)
- **Reads:** `root_cause == ""` → returns `Command(goto="log_investigator_agent")`.

### Step 2 — `log_investigator_agent`
- **Reads:** `alert_summary`, `raw_logs`.
- **What happens:** LLM identifies connection-pool exhaustion caused by the unindexed query in `deploy-v2.14.0`.
- **Output:** `Command(goto="supervisor_agent", update={"root_cause": "<2-sentence root cause>"})`

### Step 3 — `supervisor_agent` (Turn 2)
- **Reads:** `root_cause` is set, `mitigation_plan == ""` → returns `Command(goto="runbook_agent")`.

### Step 4 — `runbook_agent`
- **Reads:** `root_cause`.
- **What happens:** LLM produces 3 numbered mitigation steps (e.g., roll back `deploy-v2.14.0`, clear/drain stuck DB connections, add DB index before redeploy).
- **Output:** `Command(goto="supervisor_agent", update={"mitigation_plan": "<3 numbered steps>"})`

### Step 5 — `supervisor_agent` (Turn 3)
- **Reads:** `mitigation_plan` is set, `status_update == ""` → returns `Command(goto="comms_agent")`.

### Step 6 — `comms_agent`
- **Reads:** `alert_summary`, `root_cause`, `mitigation_plan`.
- **What happens:** Drafts a safe external status-page update without leaking internal infrastructure details.
- **Output:** `Command(goto="supervisor_agent", update={"status_update": "<2-sentence customer update>"})`

### Step 7 — `supervisor_agent` (Turn 4) → `END`
- **Reads:** `root_cause`, `mitigation_plan`, and `status_update` are all non-empty → returns `Command(goto=END)`.
