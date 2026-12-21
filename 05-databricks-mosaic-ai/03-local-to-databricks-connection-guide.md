# 03 — Local-to-Databricks Free Edition Connection Guide

> Use this guide **whenever you are ready** to connect the local [`usecase-credit-policy-copilot/`](./usecase-credit-policy-copilot/) project to a live **Databricks Free Edition** workspace.

---

## 1. Create Your Free Edition Workspace (2 Minutes)

1. Go to [Databricks Free Edition](https://www.databricks.com/product/free-edition) (or [login.databricks.com](https://login.databricks.com)) and sign up with Google, Microsoft, or a personal email (no credit card required).
2. Open your workspace and copy the **Workspace URL** from the browser address bar, for example:
   `https://dbc-xxxxxxxx-xxxx.cloud.databricks.com`

---

## 2. Install Databricks CLI & Authenticate Locally (Windows PowerShell)

```powershell
# Install Databricks CLI
winget install Databricks.DatabricksCLI

# Verify installation
databricks --version

# Recommended: OAuth U2M interactive login
databricks auth login --host https://<your-free-edition-workspace-url> --profile free-ed
```

**Alternative (Personal Access Token / PAT):**
1. Workspace UI (top-right profile icon) → **User Settings** → **Developer** → **Access tokens** → Generate new token.
2. Set environment variables in PowerShell:
   ```powershell
   $env:DATABRICKS_HOST = "https://<your-free-edition-workspace-url>"
   $env:DATABRICKS_TOKEN = "dapi..."
   ```

---

## 3. Provision Tables & UC Functions in Free Edition

1. In the Databricks Workspace, open **SQL Editor** (using your `2X-Small` Serverless SQL Warehouse).
2. Run [`usecase-credit-policy-copilot/sql/01_setup_unity_catalog.sql`](./usecase-credit-policy-copilot/sql/01_setup_unity_catalog.sql).
   - Creates `credit_applicants` and `credit_policy_chunks` Delta tables.
   - Enables Change Data Feed (`delta.enableChangeDataFeed = true`) required for Delta Sync Vector Search.
   - Registers `get_applicant_risk_profile` and `calculate_foir_eligibility` as **Unity Catalog Functions**.
3. Create **1 AI Search / Vector Search endpoint** (1 search unit) and a **Delta Sync Index** on `credit_policy_chunks` (embedding column: `chunk_text`) from **Catalog Explorer → Create → Vector Search Index**.

---

## 4. Switch the Local Code from `local` to `databricks`

```powershell
cd 05-databricks-mosaic-ai\usecase-credit-policy-copilot
python -m pip install -r requirements.txt

$env:DATABRICKS_MODE = "databricks"
$env:DATABRICKS_CONFIG_PROFILE = "free-ed"
$env:DATABRICKS_SQL_WAREHOUSE_ID = "<your-2xs-warehouse-id>"
$env:DATABRICKS_CATALOG = "workspace"          # or your Free Edition catalog name
$env:DATABRICKS_SCHEMA = "credit_copilot"
$env:DATABRICKS_VS_ENDPOINT = "<your-ai-search-endpoint>"
$env:DATABRICKS_VS_INDEX = "workspace.credit_copilot.credit_policy_index"
$env:DATABRICKS_LLM_ENDPOINT = "databricks-meta-llama-3-3-70b-instruct"  # check AI Playground for active models

python -m src.agent --applicant APP-1001
```

---

## 5. Deploy the Streamlit UI as a Databricks App

```powershell
# Validate and deploy using Declarative Automation Bundles (DABs)
databricks bundle validate -p free-ed
databricks bundle deploy -p free-ed
```

> **Free Edition Reminders:**
> - Maximum **3 Databricks Apps** per account; apps automatically stop after **24 hours** (restart from **Compute → Apps**).
> - Free Edition is **serverless-only**; never add a classic `cluster_id` to `databricks.yml`.
> - If daily/monthly fair-usage compute quota pauses your workspace, switch `$env:DATABRICKS_MODE = "local"` to continue testing offline.
