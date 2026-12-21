# 02 — Use Case: FinTech Credit & Policy Copilot

> **Disclaimer:** Uses 100% synthetic customer IDs, mock credit scores, and sample policy rules. It is an educational architecture demo—not a real underwriting or lending system.

---

## 1. Business Problem

A digital lending team receives credit card / personal credit applications. Before recommending `APPROVE`, `MANUAL_REVIEW`, or `REJECT`, an underwriter needs two things together:
1. **Structured Applicant Data** (credit score, monthly income, existing EMIs, KYC status, account tenure) — governed in **Unity Catalog**.
2. **Unstructured Policy Rules** (minimum CIBIL/credit score tiers, FOIR debt-burden caps, manual-review overrides) — indexed in **Mosaic AI / Vector Search**.

Instead of switching between SQL dashboards and PDF policy docs, the **Credit & Policy Copilot** unifies both via governed tools, traces every step in **MLflow**, and exposes a chat + audit UI via **Databricks Apps**.

---

## 2. End-to-End Architecture (Free Edition Friendly)

```mermaid
flowchart TD
    subgraph DATA["1. Lakehouse Layer (Unity Catalog)"]
        T1["Delta Table: credit_applicants"]
        T2["Delta Table: credit_policy_chunks"]
        AIQ["SQL ai_query(): Pre-tag risk notes"] --> T1
        T2 --> VS["1 AI Search Endpoint (1 Unit)<br/>Delta Sync Index"]
    end

    subgraph TOOLS["2. Governed Tool Layer (UC Functions)"]
        UC1["UC Function: get_applicant_risk_profile(applicant_id)"]
        UC2["UC Function: calculate_foir_eligibility(income, emi, requested_limit)"]
        T1 --> UC1
    end

    subgraph AGENT["3. Agent & Observability Layer"]
        AG["Credit & Policy Copilot (src/agent.py)"]
        LLM["Foundation Model API (or Local Rules / Ollama)"]
        MLF["MLflow Tracing + Golden Eval"]
        AG <--> LLM
        AG --> UC1
        AG --> UC2
        AG --> VS
        AG -.->|"traces + metrics"| MLF
    end

    subgraph UI["4. Serving Layer (Databricks Apps)"]
        APP["Streamlit UI (app.py)<br/>Applicant Lookup + Policy Citations + Decision"]
    end

    APP <--> AG
```

---

## 3. How Each Databricks Feature Maps to Code

| Platform Feature | Where It Lives in This Use Case | Local Offline Equivalent (`DATABRICKS_MODE=local`) |
| :--- | :--- | :--- |
| **Unity Catalog Tables** | [`sql/01_setup_unity_catalog.sql`](./usecase-credit-policy-copilot/sql/01_setup_unity_catalog.sql) | In-memory synthetic records in [`src/local_store.py`](./usecase-credit-policy-copilot/src/local_store.py) |
| **SQL `ai_query()` Enrichment** | `SELECT ai_query(...)` batch tag in SQL setup | Deterministic risk-note tagger |
| **UC Functions (Governed Tools)** | `get_applicant_risk_profile`, `calculate_foir_eligibility` | Same Python signatures in `local_store.py` |
| **AI / Vector Search (RAG)** | 1 Delta Sync index queried via `databricks-vectorsearch` / SDK | Weighted keyword/TF-style policy chunk retriever |
| **Foundation Model / LangGraph** | OpenAI-compatible Databricks serving client in [`src/databricks_backend.py`](./usecase-credit-policy-copilot/src/databricks_backend.py) | Deterministic policy synthesizer (plus optional `LLM_PROVIDER=ollama` / `gemini`) |
| **MLflow Tracing & Evaluation** | `mlflow.set_tracking_uri("databricks")` + [`src/evaluate.py`](./usecase-credit-policy-copilot/src/evaluate.py) | Local JSON trace log + golden-dataset accuracy scorer |
| **Databricks Apps + DABs** | [`app.py`](./usecase-credit-policy-copilot/app.py), [`app.yaml`](./usecase-credit-policy-copilot/app.yaml), [`databricks.yml`](./usecase-credit-policy-copilot/databricks.yml) | Run `streamlit run app.py` on `localhost:8501` |

---

## 4. Decision Policy Rules Encoded in the Use Case

1. **KYC Gate:** If `kyc_status != "VERIFIED"`, decision MUST be `MANUAL_REVIEW` (never auto-approve).
2. **FOIR (Fixed Obligation to Income Ratio):**
   $$\text{FOIR} = \frac{\text{existing\_monthly\_emi} + \text{estimated\_new\_emi}}{\text{monthly\_income}}$$
   - `FOIR > 0.55` → `REJECT` (excessive debt burden).
   - `0.45 < FOIR <= 0.55` → `MANUAL_REVIEW`.
   - `FOIR <= 0.45` → Eligible for limit tier check.
3. **Credit Score Tiers:**
   - `< 650` → `REJECT`.
   - `650–719` → `MANUAL_REVIEW` (starter cap only).
   - `>= 720` + `KYC VERIFIED` + `FOIR <= 0.45` → `APPROVE` (up to `3x` monthly income).

---

## 5. Run It Locally Right Now

See [`usecase-credit-policy-copilot/README.md`](./usecase-credit-policy-copilot/README.md) for the exact one-line commands to run the CLI agent, evaluation suite, unit tests, and Streamlit UI locally without any Databricks account.
