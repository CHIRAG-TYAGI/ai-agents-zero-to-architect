"""FastAPI server for 04-langchain-lcel-rag UI (Port 8081).

Run:
  cd 04-langchain-lcel-rag
  python -m uvicorn ui.server:app --host 127.0.0.1 --port 8081
"""

import sys
from pathlib import Path
from typing import List

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

MODULE_ROOT = Path(__file__).resolve().parents[1]
if str(MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(MODULE_ROOT))

from ui.service import run_lcel_test, run_rag_query, run_structured_extraction

app = FastAPI(title="LangChain LCEL + RAG Test UI", version="1.0.0")
INDEX_HTML = Path(__file__).resolve().parent / "index.html"


class LcelRequest(BaseModel):
    tickets: List[str]
    use_live_llm: bool = False


class StructuredRequest(BaseModel):
    ticket_text: str
    use_live_llm: bool = False


class RagRequest(BaseModel):
    query: str
    use_live_llm: bool = False
    use_agentic_rag: bool = False


@app.get("/", response_class=HTMLResponse)
def dashboard():
    return INDEX_HTML.read_text(encoding="utf-8")


@app.get("/health")
def health():
    return {"status": "ok", "service": "langchain_lcel_rag_ui", "port": 8081}


@app.post("/api/lcel")
def api_lcel(req: LcelRequest):
    return run_lcel_test(req.tickets, use_live_llm=req.use_live_llm)


@app.post("/api/structured")
def api_structured(req: StructuredRequest):
    return run_structured_extraction(req.ticket_text, use_live_llm=req.use_live_llm)


@app.post("/api/rag")
def api_rag(req: RagRequest):
    return run_rag_query(req.query, use_live_llm=req.use_live_llm, use_agentic_rag=req.use_agentic_rag)
