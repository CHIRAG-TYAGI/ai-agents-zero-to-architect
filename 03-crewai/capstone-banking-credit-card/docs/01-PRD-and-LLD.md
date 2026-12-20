# CrewAI PRD & LLD: Banking Credit Card Acquisition & Marketing

> Implements the exact same Banking PRD (`FR-M1..M4`, `FR-U1..U5`, `FR-E1..E3`) using **CrewAI Flows** for deterministic compliance & routing and **focused Crews** for reasoning and copywriting.

---

## Architecture Mapping (CrewAI Flows + Crews)

```mermaid
flowchart TB
    subgraph MKT["marketing_prequal/ (MarketingPrequalFlow)"]
        DND["@start + @router: dnd_precheck"]
        SEG["Crew: LeadSegmentation + OfferPersonalizer"]
        CG["@router: compliance_copy_loop (max 2)"]
        DND -->|consent OK| SEG --> CG
        CG -->|revise| SEG
    end

    subgraph UW["acquisition_underwriting/ (UnderwritingFlow)"]
        INT["@start: intake_and_mask_pan"]
        KYC["@listen(intake): kyc_check"]
        BUR["@listen(intake): bureau_cibil"]
        FRD["@listen(intake): fraud_velocity"]
        INC["@listen(intake): income_dti_crew"]
        SYN["@listen(and_(4 checks)): underwriter_crew + regulatory_hitl_gate"]
        INT --> KYC & BUR & FRD & INC --> SYN
    end

    subgraph E2E["e2e_orchestrator/ (EndToEndBankingFlow)"]
        NBO["Crew: Issuance / Secured FD NBO Writer"]
        AUD["AuditSummary Step (Masked PAN)"]
        MKT --> UW --> NBO --> AUD
    end
```

---

## Why `Flow` + Small `Crew`s (Key Design Decision)

1. **Zero LLM Dependency on Hard Rules:** DND blocking, PAN regex/masking (`XXXXX1234F`), CIBIL/FOIR math, and `HIGH RISK` fraud overrides execute in deterministic Python `Flow` methods.
2. **Low Token Overhead on 7B Models:** Short backstories, `allow_delegation=False`, and separated `Crew`s prevent prompt bloat and role confusion.
3. **Branch-Friendly Segregation:** `marketing_prequal/`, `acquisition_underwriting/`, and `e2e_orchestrator/` share only `shared/` contracts and can live on independent team branches.
