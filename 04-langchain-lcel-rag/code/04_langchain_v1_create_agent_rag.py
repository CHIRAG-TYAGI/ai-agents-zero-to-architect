"""Lesson 4 (LangChain 1.x): Agentic RAG using `create_agent` + Policy Retriever Tool.

Demonstrates:
  - Wrapping a LangChain VectorStore retriever as a `@tool`
  - Using LangChain 1.x `create_agent(model=..., tools=[...], system_prompt=...)`
  - Grounding small/open models so they look up facts instead of hallucinating
  - Note: Requires a tool-capable LLM (Gemini, OpenAI, or Ollama `qwen2.5:7b` / `llama3.2`)
"""

import importlib
from langchain.agents import create_agent
from langchain_core.tools import tool

from model_provider import get_llm

_rag_mod = importlib.import_module("03_rag_chunking_vectorstore")
_retriever = _rag_mod.build_policy_retriever()
_format_docs = _rag_mod.format_docs


@tool
def search_bank_policy(query: str) -> str:
    """Search synthetic Apex Bank credit card fees, CIBIL rules, and compliance policies."""
    docs = _retriever.invoke(query)
    return _format_docs(docs)


if __name__ == "__main__":
    agent = create_agent(
        model=get_llm(temperature=0),
        tools=[search_bank_policy],
        system_prompt=(
            "You are an Apex Bank product specialist. ALWAYS call search_bank_policy before answering "
            "questions about fees, CIBIL scores, or approval rules, and cite [DOC-ID]."
        ),
    )
    result = agent.invoke(
        {
            "messages": [
                (
                    "user",
                    "What is the annual fee for Apex Horizon Travel Platinum, and when is Senior Officer HITL required?",
                )
            ]
        }
    )
    print("\n--- LangChain 1.x Agentic RAG Response ---\n", result["messages"][-1].content)
