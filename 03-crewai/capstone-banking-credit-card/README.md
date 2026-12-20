# Banking Credit Card Acquisition & Marketing — CrewAI Capstone

> Same enterprise **Credit Card Lead Acquisition, Marketing, Underwriting & Issuance** domain as `02-google-adk/capstone-banking-credit-card/`, rebuilt natively with **CrewAI `Flows` + `Crews`** in segregated, branch-ready folders.

> **Disclaimer:** Uses 100% synthetic customer records, synthetic PAN formats, and mock rules. Not connected to any real bank, credit bureau, or payment system.

---

## Segregated Folder Structure

| Folder | Role | Contents |
| :--- | :--- | :--- |
| [`docs/`](./docs/01-PRD-and-LLD.md) | Architecture & Design | CrewAI PRD + Flow/Crew LLD with Mermaid diagrams |
| [`shared/`](./shared/) | Platform Core | Pydantic schemas, ₹ INR card catalog, DND/PAN/CIBIL rules, `model_provider.py` |
| [`marketing_prequal/`](./marketing_prequal/) | Growth Marketing | `MarketingPrequalFlow` + Segmentation & Offer Copy Crew + DND/Compliance Loop |
| [`acquisition_underwriting/`](./acquisition_underwriting/) | Credit Risk & Fraud | `UnderwritingFlow` (`@start` parallel KYC/Bureau/Fraud/Income + `and_` + HITL gate) |
| [`e2e_orchestrator/`](./e2e_orchestrator/) | Core Platform | `EndToEndBankingFlow` composing Marketing → Underwriting → Issuance/NBO Crew + Audit |
| [`tests/`](./tests/) | QA / Compliance | Pure Python deterministic banking policy tests (`$0`, zero LLM/CrewAI needed) |

---

## Quick Run (`₹0` via Ollama/Colab or Gemini)

```powershell
python -m pip install -r 03-crewai/capstone-banking-credit-card/requirements.txt
cd 03-crewai\capstone-banking-credit-card
python -m unittest discover -s tests -v

# Set Ollama (Colab tunnel or local) or Gemini:
$env:LLM_PROVIDER="ollama"
$env:OLLAMA_BASE_URL="https://<your-tunnel>.trycloudflare.com"
$env:OLLAMA_MODEL="qwen2.5:7b"

python -m marketing_prequal.flow
python -m acquisition_underwriting.flow
python -m e2e_orchestrator.flow
```
