# Product Requirements Document (PRD): Banking Credit Card Acquisition & Marketing AI System

**Version:** 1.0  
**Domain:** Retail Banking — Credit Card Growth Marketing, Pre-Qualification, Underwriting & Issuance (India / ₹ INR Synthetic Demo)  
**Framework:** Google Agent Development Kit (ADK)

---

## 1. Business Problem & Objectives

Banks lose 40–60% of credit card applicants between marketing click and card issuance due to:
1. **Generic marketing blasts** sent to DND-opted-out or mismatched segments.
2. **High drop-off & slow underwriting** caused by sequential KYC, bureau, income, and fraud checks.
3. **Compliance risk** when AI copy promises *"guaranteed approval"* or misses APR/fee disclosures, or when models approve risky applicants despite fraud signals.
4. **Hard rejections with zero recovery** instead of offering a secured starter card (*Next-Best-Offer*).

### Target KPIs (Simulated Architecture Goals)
- **Compliance Violations:** `0` unflagged DND sends or misleading-claim creatives reaching customers.
- **Underwriting Latency:** Run KYC, Bureau, FOIR/DTI, and Fraud checks concurrently in 1 parallel stage.
- **Policy Integrity:** `100%` of `HIGH RISK` fraud or `KYC FAIL` cases blocked deterministically from auto-approval.
- **Decline Recovery:** `100%` of low-score non-fraud rejections routed to a transparent Adverse Action reason + Secured FD Card NBO.

---

## 2. Stakeholders & Personas

| Team | Primary Need | Module Owned |
| :--- | :--- | :--- |
| **Growth Marketing** | Segment leads, match the right ₹ INR card tier, personalize copy without DND violations | `marketing_prequal/` |
| **Credit Risk & Fraud** | Parallel KYC/CIBIL/FOIR/Fraud evaluation, limit sizing, strict HITL on high limits (`> ₹3,00,000`) | `acquisition_underwriting/` |
| **Compliance & Ops** | Deterministic guardrails, masked PII (`PAN`), full audit trail per application | `e2e_orchestrator/` + `shared/` |

---

## 3. Functional Requirements

### A. Marketing & Pre-Qualification (`FR-M1` to `FR-M4`)
- **`FR-M1` Consent / DND Gate:** Block outbound campaign generation immediately if `marketing_consent=False` or `dnd_registered=True`.
- **`FR-M2` Persona Segmentation:** Classify lead into a banking persona (*Salaried Tech*, *Frequent Flyer*, *Credit Builder*, *Affluent HNI*).
- **`FR-M3` Card Catalog Matching:** Select best-fit card from the bank's ₹ INR product catalog (`Cashback RuPay`, `Miles Platinum`, `Secured FD Starter`).
- **`FR-M4` Marketing Copy Guardrail Loop:** Detect banned phrases (*"guaranteed approval"*, *"instant free money"*, *"zero risk"*) and missing fee/APR disclosures; force rewrite via `LoopAgent` (`max_iterations=2`).

### B. Acquisition & Underwriting (`FR-U1` to `FR-U5`)
- **`FR-U1` Intake Validation:** Validate synthetic PAN regex (`^[A-Z]{5}[0-9]{4}[A-Z]$`), age (`>= 21`), and mask PII before logging/LLM prompts.
- **`FR-U2` Parallel Risk Checks:** Execute KYC/AML, Credit Bureau (CIBIL-style band), Income/FOIR, and Fraud Velocity concurrently via ADK `ParallelAgent`.
- **`FR-U3` Limit Sizing:** Recommend card tier and credit limit in ₹ INR based on monthly income, FOIR (`<= 50%` target), and score band.
- **`FR-U4` Deterministic Compliance Gate:** Hard-block auto-`APPROVE` if `kyc_status == "FAIL"` or `fraud_risk == "HIGH"`.
- **`FR-U5` Senior Credit Officer HITL:** Pause for human sign-off whenever requested/recommended limit `> ₹3,00,000` or borderline risk (`MANUAL_REVIEW`).

### C. End-to-End Orchestration & Audit (`FR-E1` to `FR-E3`)
- **`FR-E1` Funnel Handoff:** Pass pre-qualified offer context seamlessly into underwriting without re-collecting consent.
- **`FR-E2` Issuance vs. NBO Recovery:** Approved → generate welcome + fee summary; Rejected (non-fraud/non-KYC fail) → offer Secured FD Starter Card (`NBO`).
- **`FR-E3` Immutable Audit Summary:** Emit masked audit record (`audit_id`, masked PAN, decision path, guardrail overrides).

---

## 4. Non-Functional Requirements (NFRs)

- **`NFR-1` Segregation & Modularity:** Marketing, Underwriting, Shared Domain Rules, and E2E Orchestrator live in independent packages so teams can own separate Git branches.
- **`NFR-2` Zero-PII-Leakage:** Raw PAN is masked (`XXXXX1234X`) before reaching LLM context or audit output.
- **`NFR-3` Deterministic Core:** Financial math, DND checks, PAN regex, and compliance overrides run in deterministic Python (`BaseAgent`), never delegated to LLM probability.
- **`NFR-4` Model Portability:** Supports `₹0` local/Colab Ollama (`LiteLlm`) and Google Gemini via `shared/model_provider.py`.
