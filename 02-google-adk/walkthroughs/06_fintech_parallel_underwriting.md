# Walkthrough: `06_fintech_parallel_underwriting.py`

> **Code:** [`../code/06_fintech_parallel_underwriting.py`](../code/06_fintech_parallel_underwriting.py)  
> **Domain:** FinTech Loan Underwriting with `ParallelAgent` + Deterministic Compliance Guardrail.

## Initial State & Input
- **Session State:** `{"applicant_id": "Applicant-001 (synthetic)", "kyc_verified": True, "ip_country_mismatch": True}`
- **User Message:** `"Credit score: 735, Loan-to-income ratio: 0.32, Loan: $30,000"`

## Step-by-Step Trace
1. **`ParallelComplianceChecks` (`ParallelAgent`):** Runs 3 sub-agents concurrently, writing to 3 separate state keys:
   - `kyc_agent` → `state["kyc_report"] = "[KYC Agent] Applicant-001 (synthetic): PASS"`
   - `credit_risk_agent` → `state["credit_report"] = <1-sentence LLM credit assessment>`
   - `fraud_check_agent` → `state["fraud_report"] = "[Fraud Agent] HIGH RISK (mock IP country mismatch flag)"`
2. **`underwriter_decision_agent` (`LlmAgent`):** Reads `{kyc_report}`, `{credit_report}`, `{fraud_report}` and writes `state["llm_decision"]`.
3. **`compliance_guardrail` (`BaseAgent`):** Deterministically checks if `"HIGH RISK"` or `"FAIL"` exists; if the LLM tried to output `APPROVE`, overrides `state["final_decision"]` to `"MANUAL_REVIEW (Guardrail Override)..."`.
