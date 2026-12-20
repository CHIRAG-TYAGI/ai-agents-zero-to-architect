# Walkthrough: `06_fintech_parallel_underwriting.py`

> **Code:** [`../code/06_fintech_parallel_underwriting.py`](../code/06_fintech_parallel_underwriting.py)

1. **Parallel `@start()` Steps:** `kyc_check`, `credit_risk_crew`, and `fraud_check` execute concurrently.
2. **`@listen(and_(...)) underwriter_and_guardrail`:** Waits for all 3, runs `Senior Loan Underwriter` Crew, then runs deterministic override blocking `APPROVE` if `HIGH RISK` or `FAIL` exists.
