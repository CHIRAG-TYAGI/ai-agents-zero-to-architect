# Walkthrough: `07_sre_incident_crew_flow.py`

> **Code:** [`../code/07_sre_incident_crew_flow.py`](../code/07_sre_incident_crew_flow.py)

1. **`t1` (`SRE Log Investigator`):** Identifies connection-pool exhaustion & `deploy-v2.14.0` unindexed query.
2. **`t2` (`DevOps Runbook Specialist`, `context=[t1]`):** Drafts 3 safe mitigation steps.
3. **`t3` (`Incident Comms Lead`, `context=[t1, t2]`):** Produces 2-sentence public status update.
