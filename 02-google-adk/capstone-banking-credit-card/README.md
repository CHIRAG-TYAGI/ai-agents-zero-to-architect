# Banking Credit Card Acquisition & Marketing — Google ADK Capstone

> An enterprise-grade, multi-agent **Credit Card Lead Acquisition, Personalized Marketing, Underwriting & Issuance** system built with **Google ADK**, structured into **independently deployable / branch-friendly folders**.

> **Disclaimer:** Uses 100% synthetic customer records, synthetic PAN formats, and mock bureau/banking rules. Not connected to any real bank, credit bureau, or payment system.

---

## Segregated Folder Structure (Branch-Ready)

| Folder | Ownership / Team | What It Contains |
| :--- | :--- | :--- |
| [`docs/`](./docs/01-PRD-requirements.md) | Architecture & Product | [01-PRD-requirements.md](./docs/01-PRD-requirements.md) & [02-LLD-architecture.md](./docs/02-LLD-architecture.md) |
| [`shared/`](./shared/) | Platform / Core | Pydantic contracts, ₹ INR card catalog, synthetic banking store, `model_provider.py` |
| [`marketing_prequal/`](./marketing_prequal/) | Growth Marketing Team | Segmentation, offer personalization, TRAI DND & misleading-claim `LoopAgent` guardrail |
| [`acquisition_underwriting/`](./acquisition_underwriting/) | Credit Risk & Fraud Team | Intake, `ParallelAgent` (KYC + CIBIL + FOIR/DTI + Fraud), limit sizing, HITL gate |
| [`e2e_orchestrator/`](./e2e_orchestrator/) | Core Acquisition Platform | Composes Marketing → Underwriting → Card Issuance / Next-Best-Offer (NBO) + Audit |
| [`ui/`](./ui/README.md) | Test & Demo UIs | 3 segregated test servers: `adk web` (`8000`), Streamlit (`8501`), FastAPI + HTML (`8080`) |
| [`tests/`](./tests/) | QA / Compliance | Pure Python unit tests for deterministic banking & regulatory rules (`$0`, no LLM needed) |

---

## Quick Setup (`₹0` via Ollama/Colab or Gemini)

```powershell
python -m pip install -r 02-google-adk/capstone-banking-credit-card/requirements.txt

# Option A: Free Ollama (Local or Colab Tunnel)
$env:LLM_PROVIDER="ollama"
$env:OLLAMA_BASE_URL="https://<your-tunnel>.trycloudflare.com"
$env:OLLAMA_MODEL="qwen2.5:7b"   # or qwen2.5vl:7b / llama3.2
$env:OLLAMA_NUM_CTX="4096"
```

Run directly from inside `02-google-adk/capstone-banking-credit-card/`:
```powershell
cd 02-google-adk\capstone-banking-credit-card
python -m unittest discover -s tests -v
python -m marketing_prequal.run_marketing_pipeline
python -m acquisition_underwriting.run_underwriting_pipeline
python -m e2e_orchestrator.run_e2e_banking_flow
```
