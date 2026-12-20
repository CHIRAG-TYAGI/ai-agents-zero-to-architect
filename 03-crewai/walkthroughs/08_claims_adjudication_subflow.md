# Walkthrough: `08_claims_adjudication_subflow.py`

> **Code:** [`../code/08_claims_adjudication_subflow.py`](../code/08_claims_adjudication_subflow.py)

1. **`@start intake_and_cap`:** Deterministically sets Gold cap `$5000` and eligible amount `$950.00`.
2. **`@listen run_audit_team_crew`:** Isolated 2-agent Crew (`Policy Auditor` → `Medical Coder`) produces `audit_summary`.
3. **`@listen payout_decision_step`:** `Claims Payout Approver` Crew outputs final 2-sentence adjudication decision.
