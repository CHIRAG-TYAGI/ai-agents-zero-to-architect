"""Server 3: FastAPI REST API + Interactive HTML Dashboard (Port 8080).

Run:
  cd 02-google-adk/capstone-banking-credit-card
  uvicorn ui.fastapi_dashboard.server:app --host 127.0.0.1 --port 8080
"""

import sys
from pathlib import Path
from typing import Optional

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

CAPSTONE_ROOT = Path(__file__).resolve().parents[2]
if str(CAPSTONE_ROOT) not in sys.path:
    sys.path.insert(0, str(CAPSTONE_ROOT))

from shared.schemas import CreditApplication, LeadProfile
from ui.service import evaluate_e2e, evaluate_marketing, evaluate_underwriting

app = FastAPI(title="Banking Credit Card ADK Test API", version="1.0.0")
INDEX_HTML = Path(__file__).resolve().parent / "index.html"


class MarketingRequest(BaseModel):
    lead: LeadProfile
    use_live_adk: bool = False
    custom_pitch: Optional[str] = None


class UnderwritingRequest(BaseModel):
    application: CreditApplication
    use_live_adk: bool = False
    officer_approved: Optional[bool] = None


class E2ERequest(BaseModel):
    lead: LeadProfile
    application: CreditApplication
    use_live_adk: bool = False
    officer_approved: Optional[bool] = None
    custom_pitch: Optional[str] = None


@app.get("/", response_class=HTMLResponse)
def serve_dashboard():
    return INDEX_HTML.read_text(encoding="utf-8")


@app.get("/health")
def health():
    return {"status": "ok", "service": "fastapi_dashboard", "port": 8080}


@app.post("/api/marketing")
def api_marketing(req: MarketingRequest):
    return evaluate_marketing(req.lead, use_live_adk=req.use_live_adk, custom_pitch=req.custom_pitch)


@app.post("/api/underwrite")
def api_underwrite(req: UnderwritingRequest):
    return evaluate_underwriting(req.application, use_live_adk=req.use_live_adk, officer_approved=req.officer_approved)


@app.post("/api/e2e")
def api_e2e(req: E2ERequest):
    return evaluate_e2e(
        req.lead,
        req.application,
        use_live_adk=req.use_live_adk,
        officer_approved=req.officer_approved,
        custom_pitch=req.custom_pitch,
    )
