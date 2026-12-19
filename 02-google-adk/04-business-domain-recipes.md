# 04 — 5 Business-Domain Multi-Agent Recipes in Google ADK

> Exact same **5 real-world business domains** as `01-langgraph/`—rebuilt natively in **Google ADK** using `SequentialAgent`, `ParallelAgent`, `LoopAgent`, `LlmAgent`, and `BaseAgent` so you can compare both frameworks side-by-side.

---

## Summary Matrix (ADK vs. LangGraph Mapping)

| # | Business Domain | ADK Architecture | LangGraph Equivalent | Runnable Script |
| :--- | :--- | :--- | :--- | :--- |
| **1** | **E-Commerce Support & Refunds** | `SequentialAgent` + `BaseAgent` Policy + HITL Gate | Conditional Routing + `interrupt()` | [`05_ecommerce_refund_triage_hitl.py`](./code/05_ecommerce_refund_triage_hitl.py) |
| **2** | **FinTech Loan & Fraud Underwriting** | `ParallelAgent` (3 checks) → `SequentialAgent` → Guardrail `BaseAgent` | Parallel Fan-Out + `operator.add` | [`06_fintech_parallel_underwriting.py`](./code/06_fintech_parallel_underwriting.py) |
| **3** | **SaaS DevOps / SRE Incident Copilot** | `SequentialAgent` (Log → Runbook → Comms) sharing `session.state` | `Command(goto=...)` Supervisor | [`07_sre_incident_command_supervisor.py`](./code/07_sre_incident_command_supervisor.py) |
| **4** | **Insurance / Healthcare Claims** | Nested `SequentialAgent` (`medical_audit_team`) + `temp:` State | Subgraph with Private State | [`08_claims_adjudication_subagent.py`](./code/08_claims_adjudication_subagent.py) |
| **5** | **B2B Market Research & Strategy** | `ParallelAgent` (3 Analysts) → `LoopAgent` (`Writer` ↔ `Critic` + `Escalate`) | `Send()` Map-Reduce + Reflection | [`09_market_research_parallel_loop.py`](./code/09_market_research_parallel_loop.py) |

---

## Recipe 1: E-Commerce Customer Support & Refund Ops

**Use Case:** Triage customer ticket (`triage_agent`), check return eligibility against mock orders (`policy_agent` `BaseAgent`), and require manager confirmation before processing refunds `> $100` (`resolution_agent` `BaseAgent`).

```mermaid
flowchart LR
    START((START)) --> T["triage_agent (LlmAgent)<br/>output_key='category'"]
    T --> P["policy_agent (BaseAgent)<br/>checks MOCK_ORDERS"]
    P --> R["resolution_agent (BaseAgent)"]
    R -->|"refund > $100 & not approved"| H["Pause & Ask Manager"]
    H -->|"Re-run with approved=True"| R
    R -->|"resolved"| END((END))
```

---

## Recipe 2: FinTech Loan & Fraud Underwriting

**Use Case:** Run `kyc_agent`, `credit_risk_agent`, and `fraud_check_agent` concurrently inside `ParallelAgent`, pass all 3 distinct `session.state` outputs to `underwriter_decision_agent`, and enforce a deterministic `compliance_guardrail_agent` (`BaseAgent`) so `HIGH RISK` fraud can **never** be auto-approved!

```mermaid
flowchart TD
    START((START)) --> PAR["ParallelAgent"]
    PAR --> KYC["kyc_agent (BaseAgent)<br/>state['kyc_report']"]
    PAR --> CR["credit_risk_agent (LlmAgent)<br/>state['credit_report']"]
    PAR --> FR["fraud_check_agent (BaseAgent)<br/>state['fraud_report']"]
    KYC --> UW["underwriter_decision_agent (LlmAgent)"]
    CR --> UW
    FR --> UW
    UW --> GR["compliance_guardrail_agent (BaseAgent)<br/>Blocks APPROVE if HIGH RISK"]
    GR --> END((END))
```

---

## Recipe 3: SaaS DevOps / SRE Incident Response Copilot

**Use Case:** Orchestrate `log_investigator_agent` → `runbook_agent` → `comms_agent` inside a `SequentialAgent`, passing `{root_cause}` and `{mitigation_plan}` automatically through `session.state` without spending extra LLM tokens on supervisor routing.

```mermaid
flowchart LR
    START((START)) --> LOG["log_investigator_agent<br/>output_key='root_cause'"]
    LOG --> RB["runbook_agent<br/>reads {root_cause}<br/>output_key='mitigation_plan'"]
    RB --> COM["comms_agent<br/>reads {root_cause}, {mitigation_plan}<br/>output_key='status_update'"]
    COM --> END((END))
```

---

## Recipe 4: Healthcare / Insurance Claims Adjudication

**Use Case:** Mirror LangGraph's subgraph encapsulation using a nested `SequentialAgent` (`medical_audit_team`) whose internal `temp:coverage_notes` stay scoped to the audit pipeline, handing only a clean `audit_summary` to `payout_approver_agent`.

```mermaid
flowchart LR
    START((START)) --> IN["intake_agent (BaseAgent)"]
    IN --> SG
    subgraph SG ["medical_audit_team (SequentialAgent)"]
        PA["policy_auditor_agent (BaseAgent)"] --> MC["medical_coder_agent (LlmAgent)"]
    end
    SG -->|"state['audit_summary']"| PAY["payout_approver_agent (LlmAgent)"]
    PAY --> END((END))
```

---

## Recipe 5: B2B Market Research & Strategy Brief

**Use Case:** Execute 3 specialized competitor analysts concurrently via `ParallelAgent` (each writing to its own `finding_1..3` key), then enter a `LoopAgent(max_iterations=2)` pairing `strategy_writer_agent` with `critic_agent` + `LoopExitChecker` (`BaseAgent` emitting `EventActions(escalate=True)` when `APPROVED`).

```mermaid
flowchart TD
    START((START)) --> PAR["ParallelAgent (3 Analysts)"]
    PAR --> A1["analyst_langgraph"]
    PAR --> A2["analyst_google_adk"]
    PAR --> A3["analyst_aws_strands"]
    A1 --> LOOP
    A2 --> LOOP
    A3 --> LOOP
    subgraph LOOP ["LoopAgent (max_iterations=2)"]
        SW["strategy_writer_agent"] --> CR["critic_agent"] --> EX["LoopExitChecker (escalate=True on APPROVE)"]
    end
    LOOP --> END((END))
```
