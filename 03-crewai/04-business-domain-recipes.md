# 04 — 5 Business-Domain Multi-Agent Recipes in CrewAI

> Same **5 real-world business domains** as `01-langgraph/` and `02-google-adk/`, built with **CrewAI `Flows` + `Crews`**.

---

## Summary Matrix (CrewAI vs. ADK vs. LangGraph)

| # | Business Domain | CrewAI Pattern | Runnable Script |
| :--- | :--- | :--- | :--- |
| **1** | **E-Commerce Support & Refunds** | `Flow` (`@router` triage + deterministic policy + HITL gate) + Support `Crew` | [`05_ecommerce_refund_triage_hitl.py`](./code/05_ecommerce_refund_triage_hitl.py) |
| **2** | **FinTech Loan & Fraud Underwriting** | Parallel `@start()` checks + `and_()` fan-in + Underwriter `Crew` + Guardrail | [`06_fintech_parallel_underwriting.py`](./code/06_fintech_parallel_underwriting.py) |
| **3** | **SaaS DevOps / SRE Incident Copilot** | 3-Agent Sequential `Crew` (`Log Analyst` → `Runbook` → `Comms`) | [`07_sre_incident_crew_flow.py`](./code/07_sre_incident_crew_flow.py) |
| **4** | **Insurance / Healthcare Claims** | `Flow` Intake + Isolated Audit `Crew` (`Policy` + `Coder`) + Payout `Crew` | [`08_claims_adjudication_subflow.py`](./code/08_claims_adjudication_subflow.py) |
| **5** | **B2B Market Research & Strategy** | Parallel `@start()` Analysts + `and_()` → Writer/Critic `Flow` Loop | [`09_market_research_parallel_loop.py`](./code/09_market_research_parallel_loop.py) |

---

## Mermaid Flows (Highlights)

### Recipe 2 — FinTech Parallel Underwriting (`@start` + `and_` + Guardrail)
```mermaid
flowchart TD
    S1["@start: kyc_check"] --> SYNC["@listen(and_(kyc, credit, fraud)):<br/>underwriter_crew + guardrail"]
    S2["@start: credit_risk_crew"] --> SYNC
    S3["@start: fraud_check"] --> SYNC
    SYNC --> END((END))
```

### Recipe 5 — Market Research (`@start` Parallel + `@router` Critique Loop)
```mermaid
flowchart TD
    A1["@start: analyze_langgraph"] --> WR["@listen(and_): strategy_writer_crew"]
    A2["@start: analyze_adk"] --> WR
    A3["@start: analyze_crewai"] --> WR
    WR --> CR["critic_crew + @router"]
    CR -->|"revise & count < 2"| WR
    CR -->|"approve or max_rev"| END((END))
```
