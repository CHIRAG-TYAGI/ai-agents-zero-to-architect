# Module 05 — Databricks Mosaic AI + LangGraph (Free Edition Blueprint)

> **What we are building here:** An end-to-end **Tool-Augmented Agentic RAG (Compound AI)** application — **FinTech Credit & Policy Copilot** — engineered specifically to run inside **Databricks Free Edition** limits **and** run 100% offline on a local machine at `$0`.

> **Disclaimer:** Uses 100% synthetic customer IDs, mock credit scores, and sample policy rules. This module is strictly for architecture learning and prototyping—not real lending, credit underwriting, or financial advice.

---

## 1. Why This Module Exists (Mental Model)

Earlier modules in this repository (`01-langgraph`, `02-google-adk`, `03-crewai`) focus on **agent orchestration**. In real enterprise architectures, orchestration is only one layer—you also need governed tables, deterministic SQL tools, auto-synced vector indexes, experiment/trace observability, and managed app hosting.

**Databricks Mosaic AI** provides that full Data + AI platform around your agent:

| Layer | Role in This Project | Offline Local Mirror (`DATABRICKS_MODE=local`) | Live Cloud Implementation (`DATABRICKS_MODE=databricks`) |
| :--- | :--- | :--- | :--- |
| **Orchestrator** | 4-node stateful workflow (`fetch → foir → rag → decision`) | **LangGraph** `StateGraph` (`src/agent.py`) | **LangGraph** `StateGraph` (`src/agent.py`) |
| **Structured Data** | Applicant income, existing EMIs, credit score, KYC status | In-memory synthetic dict (`src/local_store.py`) | **Unity Catalog Delta Table** (`workspace.credit_copilot.credit_applicants`) |
| **Governed Tools** | Exact profile lookup & FOIR debt-burden calculation | Python mirror functions in `src/local_store.py` | **Unity Catalog SQL Functions** executed via `StatementExecutionAPI` on `2X-Small` Serverless SQL Warehouse |
| **SQL AI Enrichment** | Batch risk-note classification | Pre-tagged synthetic labels | Databricks SQL **`ai_query()`** |
| **Policy RAG** | Unstructured underwriting rules (`POL-01`..`POL-04`) | Pure-Python TF-IDF ranker (`rank_policy_chunks`) | **Mosaic AI Vector Search** Delta Sync index (`credit_policy_index`) with live UC Delta fallback while provisioning |
| **Compliance Gate** | Hard KYC, FOIR cap, and score-band enforcement | `evaluate_underwriting_decision()` | Same deterministic gate preventing LLM hallucination on decisions |
| **LLM Synthesis** | Grounded human-readable underwriter summary | Deterministic formatter (or optional local Ollama / OpenAI) | **Databricks Foundation Model Serving** (`databricks-meta-llama-3-3-70b-instruct`) |
| **Observability & Eval** | Step traces, FOIR metrics, 4-case golden dataset | `.local_traces.jsonl` + `src/evaluate.py` | **Managed MLflow** (`/Users/<user>/credit_copilot_traces`) + `src/evaluate.py` |
| **Web UI & Hosting** | Interactive underwriter console + golden eval runner | `streamlit run app.py` (`localhost:8501`) | **Databricks Apps** (`app.py` + `app.yaml`, deployed via `src/deploy_app.py` or `databricks.yml`) |

---

## 2. Architecture Overview (Three Execution Modes)

```mermaid
flowchart TD
    UI["Streamlit UI (app.py) / CLI (src/agent.py)"] --> AG["LangGraph StateGraph (4 Nodes)<br/>1. fetch_applicant -> 2. compute_foir -> 3. retrieve_policy -> 4. synthesize_decision"]

    AG --> MODE{"DATABRICKS_MODE"}

    MODE -->|"local ($0 offline)"| LOC["Local Backend (src/local_store.py)<br/>Synthetic Dict + Python TF-IDF + .local_traces.jsonl"]
    MODE -->|"databricks (Free Edition)"| DBX["Databricks Backend (src/databricks_backend.py)"]

    subgraph CLOUD["Databricks Free Edition Workspace"]
        SQL["Serverless SQL Warehouse (2X-Small)<br/>UC Tables + UC SQL Functions"]
        VS["AI Search Endpoint (1 Unit)<br/>Delta Sync Index: credit_policy_index"]
        FMA["Foundation Model Serving<br/>databricks-meta-llama-3-3-70b-instruct"]
        MLF["Managed MLflow Experiment & Run Logs"]
        APP["Databricks Apps (Serverless Streamlit)"]
    end

    DBX --> SQL
    DBX --> VS
    DBX --> FMA
    DBX --> MLF
    APP -.->|"runs in cloud"| AG
```

### Supported Modes
1. **Local Offline Mode (`DATABRICKS_MODE=local`, default):** Zero cloud account or API keys needed. Runs unit tests, CLI, golden evaluation, and Streamlit UI on your laptop.
2. **Live Databricks Free Edition Mode (`DATABRICKS_MODE=databricks`):** Connects via OAuth U2M (`databricks auth login`) to real Unity Catalog tables/functions, Vector Search, Foundation Model Serving, MLflow, and Databricks Apps.
3. **Hybrid Mode (Local Orchestrator + Databricks Data/MLflow + Colab/Ollama LLM):** Keep Unity Catalog + MLflow on Databricks while routing LLM inference from your PC to a local or Colab-hosted Ollama endpoint (`LLM_PROVIDER=ollama`), bypassing Databricks Free Edition outbound domain restrictions.

---

## 3. Repository Contents

| Path | Purpose |
| :--- | :--- |
| [`01-basics-and-free-edition-mental-model.md`](./01-basics-and-free-edition-mental-model.md) | Databricks Mosaic AI vs. LangGraph/ADK/CrewAI, Free Edition quotas, and 2-mode adapter pattern |
| [`02-fintech-credit-policy-copilot.md`](./02-fintech-credit-policy-copilot.md) | End-to-end FinTech Credit & Policy Copilot design, underwriting rules, and Mermaid diagrams |
| [`03-local-to-databricks-connection-guide.md`](./03-local-to-databricks-connection-guide.md) | Step-by-step guide to create a Databricks Free Edition workspace, authenticate CLI, and connect |
| [`usecase-credit-policy-copilot/`](./usecase-credit-policy-copilot/README.md) | Full runnable project (`src/`, `sql/`, `tests/`, `app.py`, `app.yaml`, `databricks.yml`) |

---

## 4. Databricks Free Edition Constraints Accounted For

Everything in this module is explicitly engineered to stay within **Databricks Free Edition** boundaries:
- **Serverless-Only Compute:** No classic cluster IDs anywhere (`databricks.yml`, `setup_databricks.py`, `deploy_app.py`).
- **1 SQL Warehouse (`2X-Small`):** Automatically discovered by `DatabricksBackend._resolve_warehouse_id()`.
- **1 AI Search / Vector Search Endpoint (1 search unit):** Uses a single `TRIGGERED` Delta Sync index (`credit_policy_index`) with standard `similarity_search()` (avoids unsupported Direct Vector Access).
- **No GPU Serving / Provisioned Throughput:** Uses Free Edition's active Foundation Model serving endpoints (e.g., `databricks-meta-llama-3-3-70b-instruct`, `databricks-gte-large-en`).
- **Databricks Apps Cap (Max 3 apps, 24h auto-stop):** Single serverless Streamlit app with `AppResource` bindings and automatic Unity Catalog `GRANT` setup for its Service Principal.
- **Outbound Internet Whitelist:** Workspace compute restricts outbound internet to trusted domains; `local` and Hybrid modes let you test freely from your PC without hitting network blocks.

---

## 5. Quick Start

Jump directly to [`usecase-credit-policy-copilot/README.md`](./usecase-credit-policy-copilot/README.md) for:
- **Phase 1 (Local `$0`):** Run unit tests, CLI, golden evaluation, and `streamlit run app.py`.
- **Phase 2 (Databricks Free Edition):** Provision Unity Catalog + Vector Search (`python -m src.setup_databricks`), run live agent (`DATABRICKS_MODE=databricks`), and deploy to Databricks Apps (`python -m src.deploy_app`).
