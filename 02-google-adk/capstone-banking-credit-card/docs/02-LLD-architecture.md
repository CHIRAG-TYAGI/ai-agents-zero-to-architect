# Low-Level Design (LLD): Banking Credit Card Acquisition & Marketing System

> Detailed component architecture, ADK agent contracts, `session.state` schema, sequence flows, and deterministic safety boundaries.

---

## 1. High-Level Component Architecture

```mermaid
flowchart TB
    subgraph SHARED["shared/ (Platform Contracts & Rules)"]
        SCH["schemas.py (Pydantic Models)"]
        STR["mock_banking_store.py (Catalog, Bureau, DND, Rules)"]
        MP["model_provider.py (Ollama LiteLlm / Gemini)"]
    end

    subgraph MKT["marketing_prequal/ (Growth Marketing)"]
        SEG["LeadSegmentationAgent (LlmAgent)"]
        OFF["OfferPersonalizerAgent (LlmAgent)"]
        CG["MarketingConsentGuardrailAgent (BaseAgent)"]
        SEG --> OFF --> CG
        CG -->|"rewrite if violation"| OFF
    end

    subgraph UW["acquisition_underwriting/ (Credit Risk & Fraud)"]
        INT["ApplicationIntakeAgent (BaseAgent)"]
        PAR["ParallelRiskEngine (ParallelAgent)"]
        KYC["KycAmlAgent (BaseAgent)"]
        BUR["BureauCibilAgent (BaseAgent)"]
        INC["IncomeDtiAgent (LlmAgent)"]
        FRD["FraudVelocityAgent (BaseAgent)"]
        CRD["CreditUnderwriterAgent (LlmAgent)"]
        HITL["RegulatoryHitlGateAgent (BaseAgent)"]
        INT --> PAR
        PAR --> KYC & BUR & INC & FRD
        KYC & BUR & INC & FRD --> CRD --> HITL
    end

    subgraph E2E["e2e_orchestrator/ (Core Funnel)"]
        NBO["IssuanceAndNboAgent (LlmAgent)"]
        AUD["AuditSummaryAgent (BaseAgent)"]
        MKT --> UW --> NBO --> AUD
    end
```

---

## 2. End-to-End Sequence & Guardrail Flow

```mermaid
sequenceDiagram
    autonumber
    participant User as Applicant / Marketer
    participant Mkt as marketing_prequal
    participant UW as acquisition_underwriting
    participant Gate as RegulatoryHitlGateAgent
    participant Officer as Credit Officer (HITL)
    participant E2E as IssuanceAndNboAgent

    User->>Mkt: Lead Profile (consent, income, spend)
    Mkt->>Mkt: Check DND + Segment + Offer + Copy Loop
    alt DND Registered or No Consent
        Mkt-->>User: BLOCKED (No marketing sent)
    else Consent OK & Copy Compliant
        Mkt->>UW: Qualified Offer + Application Input
        UW->>UW: Intake (Mask PAN, Validate Age)
        par Parallel Risk Checks
            UW->>UW: KycAmlAgent
            UW->>UW: BureauCibilAgent
            UW->>UW: IncomeDtiAgent
            UW->>UW: FraudVelocityAgent
        end
        UW->>Gate: LLM Recommended Limit & Decision
        alt Fraud HIGH or KYC FAIL
            Gate-->>E2E: Force REJECT / MANUAL_REVIEW (Override)
        else Limit > ₹3,00,000 or Borderline
            Gate-->>Officer: Pause (hitl_pending=True, escalate=True)
            Officer->>Gate: Approve / Reject decision
        end
        Gate->>E2E: Final Decision
        E2E-->>User: Welcome Pack OR Decline + Secured Card NBO + Audit
    end
```

---

## 3. `session.state` Contract (Shared Memory Schema)

| Key | Scope / Prefix | Producer | Consumers | Type / Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `lead_profile` | Session | Caller / Init | Marketing & Intake | `dict` (income, city, spend, consent, dnd) |
| `application` | Session | Caller / Init | Underwriting | `dict` (applicant_id, pan_masked, age, existing_emi, etc.) |
| `marketing_segment` | Session | `LeadSegmentationAgent` | `OfferPersonalizerAgent` | `str` |
| `recommended_card` | Session | `OfferPersonalizerAgent` | `IssuanceAndNboAgent` | `str` |
| `marketing_pitch` | Session | `OfferPersonalizerAgent` | `MarketingConsentGuardrailAgent` | `str` |
| `marketing_status` | Session | `MarketingConsentGuardrailAgent` | E2E Orchestrator | `APPROVED` / `BLOCKED_DND` / `NEEDS_REVISION` |
| `temp:raw_pan_valid` | `temp:` | `ApplicationIntakeAgent` | `KycAmlAgent` | `bool` (never persisted) |
| `kyc_report` | Session | `KycAmlAgent` | `CreditUnderwriterAgent`, `Gate` | `str` |
| `bureau_report` | Session | `BureauCibilAgent` | `CreditUnderwriterAgent`, `Gate` | `str` |
| `income_dti_report` | Session | `IncomeDtiAgent` | `CreditUnderwriterAgent` | `str` |
| `fraud_report` | Session | `FraudVelocityAgent` | `CreditUnderwriterAgent`, `Gate` | `str` |
| `proposed_limit_inr` | Session | `BureauCibilAgent` / `Underwriter` | `RegulatoryHitlGateAgent` | `int` (₹ INR) |
| `final_decision` | Session | `RegulatoryHitlGateAgent` | `IssuanceAndNboAgent`, `Audit` | `APPROVE` / `MANUAL_REVIEW` / `REJECT` |
| `hitl_pending` | Session | `RegulatoryHitlGateAgent` | Caller / Officer UI | `bool` |
| `officer_approved` | Session | Caller / Credit Officer | `RegulatoryHitlGateAgent` | `bool | None` |
| `audit_record` | Session | `AuditSummaryAgent` | Compliance Log / Caller | `dict` (masked PII + guardrail trail) |

---

## 4. Deterministic Policy Rules (Implemented in Code, Never Left to LLM)

1. **PII Masking (`mask_pan`):** Any PAN `ABCDE1234F` is masked to `XXXXX1234F` before being placed into prompts or `audit_record`.
2. **Marketing Consent & Copy Rules (`validate_marketing_copy`):**
   - `dnd_registered=True` or `marketing_consent=False` → immediate `BLOCKED_DND` (`escalate=True`).
   - Prohibited phrases (`"guaranteed approval"`, `"100% approved"`, `"zero risk"`, `"free money"`) or missing `"fee"`/`"APR"`/`"T&C"` mention → `NEEDS_REVISION` (triggers `LoopAgent` rewrite).
3. **Underwriting & Limit Formula (`calculate_eligible_limit_inr`):**
   - Age `< 21` or invalid PAN → `REJECT`.
   - `FOIR = existing_emi / monthly_income`. If `FOIR > 0.55` → cap/flag high debt burden.
   - `CIBIL < 650` → ineligible for unsecured cards (`0` unsecured limit; eligible for **Secured FD Starter Card** NBO if no KYC/fraud block).
   - `CIBIL 650–749` → base limit `2× monthly_income` (capped at `₹2,00,000`).
   - `CIBIL >= 750` → base limit `3× monthly_income` (if `> ₹3,00,000`, triggers **Senior Credit Officer HITL**).
4. **Hard Compliance Override (`RegulatoryHitlGateAgent`):**
   - `KYC FAIL` or `Fraud HIGH RISK` → unconditionally overrides any LLM `APPROVE` to `REJECT` / `MANUAL_REVIEW`.
