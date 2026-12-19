# Walkthrough: `08_claims_adjudication_subgraph.py`

> **Code:** [`../code/08_claims_adjudication_subgraph.py`](../code/08_claims_adjudication_subgraph.py)<br>
> **Domain:** Synthetic insurance-claims workflow (Parent Graph + private-state Subgraph); not for real claims or payouts.

```mermaid
flowchart LR
    START((START)) --> IN["intake_agent"]
    IN --> SG
    subgraph SG ["medical_audit_subgraph (MedicalAuditSubState)"]
        PA["policy_auditor_agent"] --> MC["medical_coder_agent"]
    end
    SG --> PAY["payout_approver_agent"]
    PAY --> END((END))
```

## Initial Input (`ClaimParentState`)

```python
{
    "claim_id": "CLM-8842",
    "plan_tier": "Gold",
    "diagnosis_code": "DX-001",
    "procedure_code": "PROC-001",
    "billed_amount": 950.0,
    "audit_summary": "",
    "coding_valid": false,
    "payout_decision": "",
}
```

---

## Step-by-Step Execution

### Step 1 — `intake_agent` (Parent Graph)
- **Reads:** `plan_tier = "Gold"`
- **Output:** `{"plan_tier": "Gold"}` (normalized/trimmed).

### Step 2 — `medical_audit_subgraph` (Private State Isolation)
`run_audit_subgraph` maps parent fields into `MedicalAuditSubState` (`coverage_notes=""`, `coding_valid=False`, `audit_summary=""`) and invokes the compiled subgraph:

1. **`policy_auditor_agent` (inside Subgraph):**
   - **Reads:** `plan_tier="Gold"`, `billed_amount=950.0`
   - **What happens:** Mock Gold cap = `5000.0`; `min(950.0, 5000.0) = 950.0`.
   - **Subgraph Output:** `{"coverage_notes": "Plan 'Gold' cap=$5000; eligible amount=$950.00."}`
2. **`medical_coder_agent` (inside Subgraph):**
   - **Reads:** `diagnosis_code`, `procedure_code`, `coverage_notes`.
   - **What happens:** Checks the synthetic pair against a tiny demo allowlist.
   - **Subgraph Output:** `{"coding_valid": True, "audit_summary": "Mock code-pair check: PASS. ..."}`

**Boundary Mapping back to Parent:** `run_audit_subgraph` returns a sanitized `audit_summary` and `coding_valid` status. The internal `coverage_notes` scratch field remains private.

### Step 3 — `payout_approver_agent` (Parent Graph)
- **Reads:** `claim_id="CLM-8842"`, `audit_summary`.
- **Output:** A simulated summary only when the mock code pair passes; otherwise the graph returns `MANUAL_REVIEW`. No real payout is approved or issued.
- **Edge:** `payout_approver_agent → END`.
