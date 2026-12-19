# Walkthrough: `06_fintech_parallel_underwriting.py`

> **Code:** [`../code/06_fintech_parallel_underwriting.py`](../code/06_fintech_parallel_underwriting.py)<br>
> **Domain:** Synthetic FinTech underwriting demo (4 nodes in a parallel Fan-Out / Fan-In Superstep); not for real lending decisions.

```mermaid
flowchart TD
    START((START)) --> KYC["kyc_agent"]
    START --> CR["credit_risk_agent"]
    START --> FR["fraud_check_agent"]
    KYC --> UW["underwriter_decision_agent"]
    CR --> UW
    FR --> UW
    UW --> END((END))
```

## Initial Input (`START`)

```python
{
    "applicant_id": "Applicant-001 (synthetic)",
    "credit_score": 735,
    "annual_income": 95000.0,
    "loan_amount": 30000.0,
    "ip_country_mismatch": True,
    "kyc_verified": True,
    "risk_reports": [],
    "final_decision": "",
}
```

---

## Step-by-Step Execution

### Superstep 1 — Parallel Fan-Out (3 Agents Run Together!)
All three nodes start from `START` in the **same superstep**:

1. **`kyc_agent`**
   - **Reads:** `applicant_id="Applicant-001 (synthetic)"`, `kyc_verified=True`
   - **Output:** `{"risk_reports": ["[KYC Agent] Applicant-001 (synthetic): PASS"]}`
2. **`credit_risk_agent`**
   - **Reads:** `credit_score=735`, `annual_income=95000.0`, `loan_amount=30000.0` (simple loan-to-income ratio `0.32`, not DTI)
   - **Output:** `{"risk_reports": ["[Credit Risk Agent] <1-sentence LLM risk assessment>"]}`
3. **`fraud_check_agent`**
   - **Reads:** `ip_country_mismatch=True` (a mock input flag only)
   - **Output:** `{"risk_reports": ["[Fraud Agent] HIGH RISK (mock IP country mismatch flag)"]}`

**Why no overwrite conflict?** `risk_reports` uses `Annotated[list[str], operator.add]`, so LangGraph merges all 3 lists cleanly into a 3-item `risk_reports` list at the end of Superstep 1.

---

### Superstep 2 — Fan-In (`underwriter_decision_agent`)
- **Reads:** `risk_reports` (now containing all 3 agent reports: KYC PASS + Credit assessment + Fraud HIGH RISK).
- **What happens:** Senior underwriter LLM weighs the mixed signals (good credit/KYC vs. IP mismatch).
- **Output:** `{"final_decision": "MANUAL_REVIEW ... <2-sentence justification>"}` *(example LLM output)*
- **Edge:** `underwriter_decision_agent → END`.
- All checks and applicant details are synthetic. The LLM output is not a real credit, KYC, or fraud decision.
