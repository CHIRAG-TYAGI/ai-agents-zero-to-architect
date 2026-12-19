# 3 Segregated UI Servers for Testing the Banking Capstone

All 3 UIs use **distinct ports** so you can run all 3 simultaneously without conflict:

| Server | Folder | Port | Best For |
| :--- | :--- | :--- | :--- |
| **1. Google ADK Web UI** | [`adk_web_playground/`](./adk_web_playground/) | `8001` | Native ADK event stream, `session.state`, and agent trace debugging |
| **2. Streamlit Workbench** | [`streamlit_app/`](./streamlit_app/) | `8501` | Fast interactive Python forms (`DND`, `CIBIL`, `HITL Approve/Reject`) |
| **3. FastAPI + HTML Dashboard** | [`fastapi_dashboard/`](./fastapi_dashboard/) | `8080` | REST endpoints (`/api/marketing`, `/api/underwrite`, `/api/e2e`) + web UI |

---

## Launch All 3 on Separate Terminals

### Server 1 — Google ADK Dev Playground (Port `8001`)
```powershell
cd 02-google-adk\capstone-banking-credit-card\ui\adk_web_playground
python -m google.adk.cli web --port 8001
# Open: http://127.0.0.1:8001
```

### Server 2 — Streamlit Banking Workbench (Port `8501`)
```powershell
cd 02-google-adk\capstone-banking-credit-card
python -m streamlit run ui/streamlit_app/app.py --server.port 8501
# Open: http://127.0.0.1:8501
```

### Server 3 — FastAPI REST + HTML Dashboard (Port `8080`)
```powershell
cd 02-google-adk\capstone-banking-credit-card
python -m uvicorn ui.fastapi_dashboard.server:app --host 127.0.0.1 --port 8080
# Open: http://127.0.0.1:8080
```
*(Both Streamlit and FastAPI support **Deterministic Offline Mode ($0, instant)** AND **Live Google ADK Mode**.)*
