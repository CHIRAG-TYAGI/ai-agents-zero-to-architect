# FinTech Credit & Policy Copilot (`Databricks Mosaic AI + LangGraph`)

> A complete, dual-mode **Tool-Augmented Agentic RAG (Compound AI)** application that automates credit card / personal limit underwriting reviews by combining **structured applicant checks (Unity Catalog SQL Functions)**, **policy retrieval (Mosaic AI Vector Search)**, **deterministic compliance gates**, **LLM synthesis (Databricks Foundation Models / Ollama)**, **MLflow observability**, and a **Databricks Apps Streamlit UI**.

> **Educational Demo Only:** All applicant profiles (`APP-1001`–`APP-1004`), income/EMI figures, and policy rules (`POL-01`–`POL-04`) are 100% synthetic.

---

## 1. What Happens Inside the Copilot (Step-by-Step)

```mermaid
flowchart LR
    A["Applicant ID + Question"] --> N1["1. fetch_applicant<br/>UC Function: get_applicant_risk_profile"]
    N1 --> N2["2. compute_foir<br/>UC Function: calculate_foir_eligibility"]
    N2 --> N3["3. retrieve_policy<br/>Vector Search / TF-IDF: POL-01..04"]
    N3 --> N4["4. synthesize_decision<br/>Deterministic Gate + LLM Narrative"]
    N4 --> TR["Log Trace & Metrics<br/>MLflow (cloud) / .local_traces.jsonl (local)"]
```

### Underwriting Rules Enforced
1. **`POL-01` (Mandatory KYC Gate):** Any `kyc_status != "VERIFIED"` forces `MANUAL_REVIEW` regardless of credit score.
2. **`POL-02` (FOIR Debt-Burden Ratio):**
   $$\text{FOIR} = \frac{\text{existing\_monthly\_emi} + (0.05 \times \text{requested\_limit})}{\text{monthly\_income}}$$
   - `> 55%` → `REJECT` (`EXCEEDS_CAP_REJECT`)
   - `45% – 55%` → `MANUAL_REVIEW` (`BORDERLINE_MANUAL_REVIEW`)
   - `<= 45%` → `ELIGIBLE`
3. **`POL-03` & `POL-04` (Credit Score & Limit Caps):**
   - `< 650` → `REJECT`
   - `650 – 719` → `MANUAL_REVIEW` (starter cap `<= 1.5x` monthly income)
   - `>= 720` + KYC Verified + FOIR `<= 45%` → `APPROVE` (up to `3x` monthly income)

---

## 2. Project File Structure

| File | Description |
| :--- | :--- |
| [`sql/01_setup_unity_catalog.sql`](./sql/01_setup_unity_catalog.sql) | Creates `workspace.credit_copilot` schema, Delta tables (`credit_applicants`, `credit_policy_chunks` with Change Data Feed), and UC SQL functions (`get_applicant_risk_profile`, `calculate_foir_eligibility`) |
| [`src/config.py`](./src/config.py) | Loads `CopilotConfig` from env vars (`DATABRICKS_MODE=local\|databricks`, `LLM_PROVIDER`, catalog/schema, endpoints) |
| [`src/local_store.py`](./src/local_store.py) | Offline mirrors of UC tables/functions, shared `rank_policy_chunks()` TF-IDF retriever, and `evaluate_underwriting_decision()` |
| [`src/databricks_backend.py`](./src/databricks_backend.py) | Lazy-loaded cloud adapter for SQL Statement Execution, Vector Search (`similarity_search` + UC Delta fallback while provisioning), Foundation Model Serving (`ChatMessage`), and MLflow logging |
| [`src/agent.py`](./src/agent.py) | LangGraph `StateGraph` orchestrator + CLI (`--applicant`, `--question`) + trace persistence |
| [`src/evaluate.py`](./src/evaluate.py) | 4-case golden-dataset evaluator checking decision accuracy and policy citation grounding |
| [`src/setup_databricks.py`](./src/setup_databricks.py) | Automated provisioning script: executes SQL DDL/functions via SQL Warehouse and creates 1 Vector Search endpoint + Delta Sync index |
| [`src/deploy_app.py`](./src/deploy_app.py) | Uploads all project files to Databricks Workspace, creates the Databricks App with SQL/LLM resource bindings, grants UC permissions to its Service Principal, and deploys |
| [`app.py`](./app.py) | Streamlit underwriter UI (metrics cards, cited policy chunks, execution trace, Golden Eval button) |
| [`app.yaml`](./app.yaml) & [`databricks.yml`](./databricks.yml) | Databricks Apps runtime config and Declarative Automation Bundle (DABs) definition |
| [`tests/test_copilot.py`](./tests/test_copilot.py) | Pure-Python `unittest` suite verifying FOIR math, retriever ranking, all 4 applicant outcomes, and golden eval |

---

## 3. Phase 1 — Run Locally (`$0`, No Databricks Account Needed)

```powershell
cd 05-databricks-mosaic-ai\usecase-credit-policy-copilot

# 1. Run unit tests (5 tests, pure Python, offline)
python -m unittest discover -s tests -v

# 2. Run golden-dataset evaluation (4 cases)
python -m src.evaluate

# 3. Run the LangGraph Copilot CLI
python -m src.agent --applicant APP-1001
python -m src.agent --applicant APP-1002 --question "Why is KYC manual review triggered?"
python -m src.agent --applicant APP-1003
python -m src.agent --applicant APP-1004

# 4. Launch the Streamlit UI (http://localhost:8501)
streamlit run app.py
```

### Optional: Use Local Ollama or OpenAI for Narrative Explanations
```powershell
$env:LLM_PROVIDER = "ollama"
$env:OLLAMA_MODEL = "llama3.2"
python -m src.agent --applicant APP-1001
```

---

## 4. Phase 2 — Connect & Deploy to Databricks Free Edition

See [`../03-local-to-databricks-connection-guide.md`](../03-local-to-databricks-connection-guide.md) for Free Edition signup details. Once you have your workspace URL:

### Step 1: Install Dependencies & Authenticate CLI
```powershell
winget install --id Databricks.DatabricksCLI -e
databricks auth login --host https://<your-workspace-url> --profile free-ed
python -m pip install -r requirements.txt
```

### Step 2: Provision Unity Catalog + Vector Search
```powershell
python -u -m src.setup_databricks
```
This automatically detects your `2X-Small` Serverless SQL Warehouse, creates `workspace.credit_copilot` tables and UC SQL functions, creates 1 Vector Search endpoint (`credit_copilot_vs`), and initializes the Delta Sync index (`workspace.credit_copilot.credit_policy_index` using `databricks-gte-large-en`).

### Step 3: Run Live Against Databricks Cloud
```powershell
$env:DATABRICKS_MODE = "databricks"
$env:DATABRICKS_CONFIG_PROFILE = "free-ed"
python -m src.agent --applicant APP-1001
```
This executes the UC SQL functions on your Serverless SQL Warehouse, retrieves policy rules, generates the grounded narrative via `databricks-meta-llama-3-3-70b-instruct`, and logs parameters/metrics/trace JSON to your Databricks MLflow experiment (`/Users/<your-email>/credit_copilot_traces`).

### Step 4: Upload Scripts & Deploy as a Databricks App
```powershell
python -u -m src.deploy_app
```
This uploads all 14 project files into `/Users/<your-email>/credit-policy-copilot`, provisions the `credit-policy-copilot` Databricks App with SQL Warehouse and Serving Endpoint permissions, grants Unity Catalog access to the app's Service Principal, and deploys the live Streamlit app. *(Alternatively, use `databricks bundle deploy -p free-ed` with `databricks.yml`.)*
