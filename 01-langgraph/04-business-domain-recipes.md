# 04 — 5 Business-Domain Multi-Agent Recipes (3+ Agents Each)

> Educational workflows showing how to combine **3–4 specialized agents** across business domains. They use synthetic inputs and mock rules; they are not production-ready systems.

---

## Summary Matrix

| # | Business Domain | Agents (3–4) | LangGraph Pattern | Runnable Script |
| :--- | :--- | :--- | :--- | :--- |
| **1** | **E-Commerce Support & Refunds** | Triage → Order Policy → Resolution | Conditional Routing + HITL (`interrupt`) | [`05_ecommerce_refund_triage_hitl.py`](./code/05_ecommerce_refund_triage_hitl.py) |
| **2** | **FinTech Loan & Fraud Underwriting** | KYC + Credit Risk + Fraud → Underwriter | Parallel Fan-Out / Fan-In Superstep (`operator.add`) | [`06_fintech_parallel_underwriting.py`](./code/06_fintech_parallel_underwriting.py) |
| **3** | **SaaS DevOps / SRE Incident Copilot** | Coordinator ↔ Log Investigator / Runbook / Comms | Dynamic Supervisor (`Command(goto=...)`) | [`07_sre_incident_command_supervisor.py`](./code/07_sre_incident_command_supervisor.py) |
| **4** | **Insurance / Healthcare Claims** | Intake → [Policy Auditor + Medical Coder] → Payout | Subgraph with Private State Isolation | [`08_claims_adjudication_subgraph.py`](./code/08_claims_adjudication_subgraph.py) |
| **5** | **B2B Market Research & Strategy** | Planner → N× Analyst → Synthesizer ↔ Critic | Dynamic Map-Reduce (`Send`) + Reflection Loop | [`09_market_research_mapreduce_reflection.py`](./code/09_market_research_mapreduce_reflection.py) |

---

## Recipe 1: E-Commerce Customer Support & Refund Ops

**Business Use Case:** Automate customer order inquiries and refund requests while enforcing return-window rules and requiring human manager sign-off for high-value refunds (`> $100`).

**Agent Roster:**
1. **`triage_agent`:** Classifies incoming ticket (`refund`, `shipping`, `faq`). The example's order ID is supplied by the caller; the agent does not extract it.
2. **`policy_agent`:** Checks mock order database + return-eligibility rules (days since delivery, item category).
3. **`resolution_agent`:** Simulates a resolution/drafts a response; triggers `interrupt()` for manager approval if `refund_amount > 100`. No real refund is issued.

```mermaid
flowchart LR
    START((START)) --> T["triage_agent"]
    T -->|refund / shipping| P["policy_agent"]
    T -->|general FAQ| R["resolution_agent"]
    P --> R
    R -->|"amount > $100"| H["interrupt: Manager Approval"]
    H -->|Command resume| END((END))
    R -->|"amount <= $100"| END
```

**Why This Pattern:** Demonstrates triage, a mock return-window rule, and an approval pause. It does not connect to a payment or order system.

---

## Recipe 2: FinTech Loan & Fraud Underwriting

**Business Use Case:** Evaluate a loan application across three independent compliance checks simultaneously, then synthesize a final underwriting decision (`APPROVE`, `MANUAL_REVIEW`, `REJECT`).

**Agent Roster (4 Agents):**
1. **`kyc_agent`:** Reads a pre-supplied mock identity-verification flag; it does not verify identity.
2. **`credit_risk_agent`:** Reviews a credit score and a simple loan-to-income ratio (not debt-to-income).
3. **`fraud_check_agent`:** Reads a pre-supplied mock IP-country-mismatch flag; it does not scan devices or transaction velocity.
4. **`underwriter_decision_agent`:** Reads all 3 parallel reports (merged via `Annotated[list[str], operator.add]`) and writes the final decision.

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

**Why This Pattern:** All 3 mock checks run in one Pregel superstep and their reports merge through `operator.add`. This demonstrates graph orchestration, not a real underwriting system.

---

## Recipe 3: SaaS DevOps / SRE Incident Response Copilot

**Business Use Case:** For a synthetic incident, route through root-cause analysis, a remediation runbook proposal, and a stakeholder status draft. This example uses a fixed stage order and does not execute mitigations or publish messages.

**Agent Roster (4 Agents):**
1. **`supervisor_agent`:** Inspects state and dynamically routes via `Command(goto=..., update=...)`.
2. **`log_investigator_agent`:** Analyzes error logs and identifies probable root cause.
3. **`runbook_agent`:** Maps root cause to safe rollback/mitigation steps.
4. **`comms_agent`:** Drafts the internal Slack update and customer-facing status note.

```mermaid
flowchart TD
    START((START)) --> SUP["supervisor_agent (Command router)"]
    SUP -->|"goto: log_investigator"| LOG["log_investigator_agent"]
    SUP -->|"goto: runbook"| RB["runbook_agent"]
    SUP -->|"goto: comms"| COM["comms_agent"]
    LOG --> SUP
    RB --> SUP
    COM --> SUP
    SUP -->|"goto: END"| END((END))
```

**Why This Pattern:** `Command(goto=..., update=...)` combines routing and state updates. This demo currently uses a fixed analysis -> runbook -> communications sequence; it does not autonomously choose arbitrary steps.

---

## Recipe 4: Healthcare / Insurance Claims Adjudication

**Business Use Case:** Process an incoming insurance claim by isolating sensitive medical coding and policy audit work inside a **Subgraph** so internal audit scratchpads never leak into the parent workflow state.

**Agent Roster (4 Agents across Parent + Subgraph):**
1. **`intake_agent` (Parent):** Structures raw claim notes (patient plan, procedure, billed amount).
2. **`policy_auditor_agent` (Subgraph):** Applies a mock plan-tier cap; it does not model deductibles or exclusions.
3. **`medical_coder_agent` (Subgraph):** Checks a synthetic code pair against a tiny demo allowlist; it does not validate real medical codes.
4. **`payout_approver_agent` (Parent):** Produces a sample summary from the sanitized audit result; this is not a real payout decision.

```mermaid
flowchart LR
    START((START)) --> IN["intake_agent"]
    IN --> SG
    subgraph SG ["medical_audit_subgraph (Private State)"]
        PA["policy_auditor_agent"] --> MC["medical_coder_agent"]
    end
    SG --> PAY["payout_approver_agent"]
    PAY --> END((END))
```

**Why This Pattern:** Subgraphs demonstrate state encapsulation and reusability. A sanitized audit summary and demo code-pair status return to the parent; internal coverage scratch data stays private.

---

## Recipe 5: B2B Market Research & Strategy Brief (`Send` + Reflection)

**Business Use Case:** Given a product space, dynamically break it into `N` targets, analyze them in parallel using `Send()`, synthesize a brief, and run a bounded critic loop. The demo uses model knowledge only; it performs no live research or source verification.

**Agent Roster (4 Agents):**
1. **`planner_agent`:** Generates a dynamic list of `N` competitors/angles to investigate.
2. **`competitor_analyst_agent` (spawned `N`× via `Send`):** Researches each assigned target independently and appends findings.
3. **`strategy_writer_agent`:** Combines parallel findings into a structured brief.
4. **`critic_agent`:** Checks completeness/actionability; loops back to `strategy_writer_agent` (up to `max_revisions`) if gaps remain.

```mermaid
flowchart TD
    START((START)) --> PL["planner_agent"]
    PL -->|"Send x N"| A1["competitor_analyst_agent #1"]
    PL -->|"Send x N"| A2["competitor_analyst_agent #2"]
    PL -->|"Send x N"| A3["competitor_analyst_agent #N"]
    A1 --> SW["strategy_writer_agent"]
    A2 --> SW
    A3 --> SW
    SW --> CR["critic_agent"]
    CR -->|"needs revision"| SW
    CR -->|"approved / max_revisions"| END((END))
```

**Why This Pattern:** Unlike static fan-out (Recipe 2), `Send()` handles a dynamic runtime number of parallel branches. At the revision limit, an unapproved brief stops and is marked for human review rather than silently approved.
