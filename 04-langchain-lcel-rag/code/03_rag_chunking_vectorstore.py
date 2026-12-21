"""Lesson 3 (LangChain): End-to-End RAG Pipeline (Chunking -> VectorStore -> Grounded Retrieval).

Runs retrieval offline for $0 using a deterministic local token-hash embedding
inside InMemoryVectorStore, and optionally synthesizes a cited LLM answer when RUN_LIVE_LLM=1.
"""

import hashlib
import math
import os
from typing import List

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableParallel, RunnablePassthrough
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_text_splitters import RecursiveCharacterTextSplitter


class LocalHashEmbeddings(Embeddings):
    """Lightweight deterministic bag-of-words hash embedding for $0 offline RAG testing."""

    def __init__(self, dims: int = 256):
        self.dims = dims

    def _embed(self, text: str) -> List[float]:
        vec = [0.0] * self.dims
        for token in text.lower().split():
            cleaned = "".join(ch for ch in token if ch.isalnum())
            if not cleaned:
                continue
            idx = int(hashlib.md5(cleaned.encode("utf-8")).hexdigest(), 16) % self.dims
            vec[idx] += 1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> List[float]:
        return self._embed(text)


SYNTHETIC_BANK_DOCS = [
    Document(
        page_content=(
            "Apex Horizon Travel Platinum Credit Card: Annual fee is INR 2,999 plus GST. "
            "Minimum CIBIL score required is 750 and minimum monthly income is INR 80,000. "
            "Includes complimentary domestic airport lounge access (2 visits per quarter)."
        ),
        metadata={"doc_id": "DOC-PLATINUM"},
    ),
    Document(
        page_content=(
            "Apex RuPay Everyday Cashback Card: Annual fee is INR 499 (waived on INR 1,00,000 annual spend). "
            "Minimum CIBIL score is 700 and minimum monthly income is INR 25,000. "
            "Earns 2% cashback on UPI grocery and dining transactions."
        ),
        metadata={"doc_id": "DOC-RUPAY"},
    ),
    Document(
        page_content=(
            "Credit Card Underwriting & Compliance Policy: Any application with HIGH fraud risk or KYC FAIL "
            "must never be auto-approved. Approved credit limits above INR 3,00,000 require Senior Credit Officer HITL review."
        ),
        metadata={"doc_id": "DOC-POLICY"},
    ),
]


def build_policy_retriever():
    splitter = RecursiveCharacterTextSplitter(chunk_size=220, chunk_overlap=40)
    chunks = splitter.split_documents(SYNTHETIC_BANK_DOCS)
    store = InMemoryVectorStore.from_documents(chunks, embedding=LocalHashEmbeddings())
    return store.as_retriever(search_kwargs={"k": 2})


def format_docs(docs: List[Document]) -> str:
    return "\n\n".join(f"[{d.metadata.get('doc_id')}] {d.page_content}" for d in docs)


if __name__ == "__main__":
    retriever = build_policy_retriever()
    query = "What is the annual fee and minimum CIBIL score for Apex Horizon Travel Platinum?"

    retrieved = retriever.invoke(query)
    print("--- Retrieved Top-2 Chunks (Offline $0) ---")
    print(format_docs(retrieved))

    if os.getenv("RUN_LIVE_LLM") == "1":
        from model_provider import get_llm

        prompt = ChatPromptTemplate.from_template(
            "Answer using ONLY the policy context below and cite [DOC-ID]. "
            "If missing, reply INSUFFICIENT_CONTEXT.\n\nContext:\n{context}\n\nQuestion: {question}"
        )
        rag_chain = (
            RunnableParallel(context=retriever | format_docs, question=RunnablePassthrough())
            | prompt
            | get_llm(temperature=0)
            | StrOutputParser()
        )
        print("\n--- Grounded RAG Answer ---\n", rag_chain.invoke(query))
