"""Service layer powering the 04-langchain-lcel-rag FastAPI Test UI (Port 8081).

Supports both:
  - Offline Mode ($0, instant): Runs LCEL Runnables, deterministic schema preview,
    and InMemoryVectorStore policy chunk retrieval without any LLM.
  - Live LLM Mode: Calls Ollama / Colab Tunnel / Gemini via code/model_provider.py
    for LCEL generation, .with_structured_output(), RAG synthesis, and `create_agent`.
"""

import importlib
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

CODE_DIR = Path(__file__).resolve().parents[1] / "code"
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

_lcel_mod = importlib.import_module("01_lcel_runnable_pipeline")
_struct_mod = importlib.import_module("02_structured_output_banking")
_rag_mod = importlib.import_module("03_rag_chunking_vectorstore")

_lcel_chain = _lcel_mod.build_lcel_pipeline()
_retriever = _rag_mod.build_policy_retriever()
_format_docs = _rag_mod.format_docs
BankingTicketSchema = _struct_mod.BankingTicketSchema


def run_lcel_test(raw_tickets: List[str], use_live_llm: bool = False) -> Dict[str, Any]:
    cleaned = [t for t in raw_tickets if t.strip()]
    if not cleaned:
        return {"error": "Provide at least one non-empty ticket."}

    inputs = [{"raw_ticket": t} for t in cleaned]
    outputs = _lcel_chain.batch(inputs) if len(inputs) > 1 else [_lcel_chain.invoke(inputs[0])]

    llm_ack = None
    if use_live_llm:
        from langchain_core.output_parsers import StrOutputParser
        from langchain_core.prompts import ChatPromptTemplate
        from model_provider import get_llm

        prompt = ChatPromptTemplate.from_template(
            "Write a 1-sentence polite support acknowledgement for category={category}: {ticket_preview}"
        )
        llm_chain = prompt | get_llm(temperature=0) | StrOutputParser()
        llm_ack = llm_chain.invoke(outputs[0])

    return {
        "mode": "live_llm" if use_live_llm else "offline_lcel",
        "count": len(outputs),
        "results": outputs,
        "live_llm_ack": llm_ack,
    }


def _offline_structured_preview(ticket_text: str) -> Dict[str, Any]:
    low = ticket_text.lower()
    if any(w in low for w in ("duplicate", "charged", "dispute", "reverse")):
        cat = "disputed_charge"
    elif any(w in low for w in ("block", "stolen", "lost", "fraud")):
        cat = "card_block"
    elif any(w in low for w in ("limit", "increase", "upgrade")):
        cat = "limit_increase"
    else:
        cat = "general_faq"

    last4_match = re.search(r"\b(\d{4})\b", ticket_text)
    amt_match = re.search(r"(?:inr|rs\.?|₹)\s*([\d,]+(?:\.\d+)?)", low)
    amount = float(amt_match.group(1).replace(",", "")) if amt_match else None
    urgency = "high" if any(w in low for w in ("urgent", "immediately", "stolen", "fraud")) else "medium"

    parsed = BankingTicketSchema(
        category=cat,
        card_last4=last4_match.group(1) if last4_match else None,
        amount_inr=amount,
        urgency=urgency,
        action_summary=f"Offline preview classified as {cat} (urgency={urgency}).",
    )
    return parsed.model_dump()


def run_structured_extraction(ticket_text: str, use_live_llm: bool = False) -> Dict[str, Any]:
    if not use_live_llm:
        return {"mode": "offline_preview", "extracted": _offline_structured_preview(ticket_text)}

    from model_provider import get_llm

    structured_llm = get_llm(temperature=0).with_structured_output(BankingTicketSchema)
    result = structured_llm.invoke(ticket_text)
    return {"mode": "live_with_structured_output", "extracted": result.model_dump()}


def run_rag_query(query: str, use_live_llm: bool = False, use_agentic_rag: bool = False) -> Dict[str, Any]:
    docs = _retriever.invoke(query)
    retrieved_chunks = [
        {"doc_id": d.metadata.get("doc_id", "UNKNOWN"), "content": d.page_content} for d in docs
    ]

    if not use_live_llm:
        return {
            "mode": "offline_retrieval",
            "query": query,
            "retrieved_chunks": retrieved_chunks,
            "answer": "Offline $0 retrieval complete. Turn ON 'Live LLM' to synthesize a cited answer.",
        }

    from model_provider import get_llm

    if use_agentic_rag:
        from langchain.agents import create_agent
        from langchain_core.tools import tool

        @tool
        def search_bank_policy(q: str) -> str:
            """Search Apex Bank credit card fees, CIBIL rules, and compliance policies."""
            return _format_docs(_retriever.invoke(q))

        agent = create_agent(
            model=get_llm(temperature=0),
            tools=[search_bank_policy],
            system_prompt=(
                "You are an Apex Bank specialist. ALWAYS call search_bank_policy before answering "
                "questions about fees, CIBIL scores, or approval rules, and cite [DOC-ID]."
            ),
        )
        res = agent.invoke({"messages": [("user", query)]})
        return {
            "mode": "live_agentic_rag_create_agent",
            "query": query,
            "retrieved_chunks": retrieved_chunks,
            "answer": res["messages"][-1].content,
        }

    from langchain_core.output_parsers import StrOutputParser
    from langchain_core.prompts import ChatPromptTemplate
    from langchain_core.runnables import RunnableParallel, RunnablePassthrough

    prompt = ChatPromptTemplate.from_template(
        "Answer using ONLY the policy context below and cite [DOC-ID]. "
        "If missing, reply INSUFFICIENT_CONTEXT.\n\nContext:\n{context}\n\nQuestion: {question}"
    )
    rag_chain = (
        RunnableParallel(context=_retriever | _format_docs, question=RunnablePassthrough())
        | prompt
        | get_llm(temperature=0)
        | StrOutputParser()
    )
    return {
        "mode": "live_lcel_rag",
        "query": query,
        "retrieved_chunks": retrieved_chunks,
        "answer": rag_chain.invoke(query),
    }
