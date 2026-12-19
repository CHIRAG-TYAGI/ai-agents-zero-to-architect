# Walkthrough: `08_claims_adjudication_subagent.py`

> **Code:** [`../code/08_claims_adjudication_subagent.py`](../code/08_claims_adjudication_subagent.py)  
> **Domain:** Insurance Claims Adjudication (Nested `SequentialAgent` + `temp:` State Scope).

## Initial State & Input
- **Session State:** `{"claim_id": "CLM-8842", "plan_tier": "Gold", "billed_amount": 950.0}`
- **User Message:** `"Claim CLM-8842: Diagnosis M54.5, Procedure 97110, Billed $950.00."`

## Step-by-Step Trace
1. **`intake_agent` (`BaseAgent`):** Normalizes `plan_tier = "Gold"`.
2. **`medical_audit_team` (Nested `SequentialAgent`):**
   - `policy_auditor_agent` computes Gold cap `$5000`, eligible `$950.00`, and stores it under `temp:coverage_notes` (invocation-scoped!).
   - `medical_coder_agent` reads `{temp:coverage_notes}` and writes clean summary to `state["audit_summary"]`.
3. **`payout_approver_agent`:** Reads `{claim_id}` and `{audit_summary}` and writes final decision to `state["payout_decision"]`.
