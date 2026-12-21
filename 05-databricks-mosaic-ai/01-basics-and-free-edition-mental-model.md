# 01 — Databricks Mosaic AI: Basics & Free Edition Mental Model

> **Databricks Mosaic AI** unifies **Data Governance (Unity Catalog)**, **RAG (AI / Vector Search)**, **Model Serving**, **Agent Evaluation (MLflow)**, and **App Hosting (Databricks Apps)** inside one Data Intelligence Platform—and **Databricks Free Edition** lets you practice the core architecture at `$0`.

---

## 1. Architectural Lens: Databricks vs. Agent Frameworks

In this repository, `01-langgraph`, `02-google-adk`, and `03-crewai` focus on **agent orchestration**. **Databricks Mosaic AI** is not a replacement for LangGraph—it is the **governed enterprise data, tool, eval, and deployment platform** underneath your agent:

| Layer | Pure Agent Frameworks (`LangGraph` / `ADK` / `CrewAI`) | Databricks Mosaic AI Platform |
| :--- | :--- | :--- |
| **Core Abstraction** | Graph / Workflow / Crew | **Data + Tools + Eval + Serving** around any agent (including LangGraph) |
| **Tools & Governance** | Python functions / MCP tools | **Unity Catalog (UC) Functions** (SQL/Python tools with RBAC & lineage) |
| **RAG / Memory** | Local Chroma/FAISS or external vector DB | **Delta Tables + AI / Vector Search** (auto-synced via Delta Sync) + **Lakebase** (Postgres) |
| **SQL + LLM Fusion** | Custom SQL tool calling | Built-in `ai_query()` in SQL + **Genie** (natural language analytics) |
| **Tracing & Eval** | Custom logging / OpenTelemetry | **MLflow Tracing** + **Mosaic AI Agent Evaluation** (LLM-as-a-judge) |
| **Deployment** | FastAPI / Streamlit self-hosted | **Model Serving** endpoints + **Databricks Apps** + **DABs** (`databricks.yml`) |

---

## 2. How Databricks Free Edition Maps to the Platform

Databricks Free Edition (which replaced the legacy Community Edition) runs on **Serverless Compute** under fair-usage quotas. Every architectural choice in this module is designed to stay strictly inside these free limits:

| Capability | Free Edition Allowance | Practical Boundary to Keep in Mind |
| :--- | :--- | :--- |
| **Notebooks & Compute** | Serverless Python/SQL notebooks + Serverless GPUs (subject to availability) | No classic custom clusters; daily/monthly fair-usage quota shuts down compute until reset |
| **SQL Warehouse & Genie** | **1 SQL Warehouse** (`2X-Small`) + **Genie** rooms | UI Genie queries throttle under heavy bursts (~20 QPM soft ceiling) |
| **AI / Vector Search** | **1 AI Search endpoint** (max **1 search unit**) | **No Direct Vector Access**; use managed Delta Sync / standard search queries |
| **Model Serving & Playground** | AI Playground + shared/pay-per-token Foundation Model APIs | **No GPU serving endpoints**, no provisioned throughput, no custom GPU models |
| **Databricks Apps** | Up to **3 Databricks Apps** | Apps auto-stop after **24 hours** (can be manually restarted anytime) |
| **Lakeflow & Lakebase** | **1 active Lakeflow pipeline** per type + **1 Lakebase project** | Scale-to-zero serverless Postgres; outbound notebook internet restricted to trusted domains |
| **Jobs & Collaboration** | Max **5 concurrent job tasks** + shared workspace (up to **5 users**) | Non-commercial learning & prototyping only |

---

## 3. Two-Mode Local Development Workflow

You do not need to edit code only inside browser notebooks. Our use case uses a **backend adapter pattern**:

```mermaid
flowchart LR
    U["User / Streamlit UI"] --> AG["Credit & Policy Copilot Agent (src/agent.py)"]
    AG --> CFG{"DATABRICKS_MODE"}
    CFG -->|"local (default, $0 offline)"| LOC["Local Backend (src/local_store.py)<br/>Synthetic Applicants + BM25 Policy Search + Trace Log"]
    CFG -->|"databricks (Free Edition)"| DBX["Databricks Backend (src/databricks_backend.py)<br/>UC SQL Functions + AI Search + Foundation Model API + MLflow"]
```

- **Today (`local` mode):** Run the full agent, deterministic credit rules, policy RAG, evaluation suite, and Streamlit UI offline on your PC with **zero cloud credentials**.
- **Later (`databricks` mode):** Run the SQL setup in Databricks Free Edition, authenticate via `databricks auth login`, flip `DATABRICKS_MODE=databricks`, and execute against real Unity Catalog, AI Search, Foundation Models, and MLflow Tracing.
