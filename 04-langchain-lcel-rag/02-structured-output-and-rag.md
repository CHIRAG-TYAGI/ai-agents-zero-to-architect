# 02 — Structured Output, RAG Pipeline & Agentic RAG

> How to eliminate JSON parsing failures with `.with_structured_output()` and ground LLM/agent answers using LangChain RAG.

---

## 1. Reliable Structured Output (`.with_structured_output`)

Never parse prose with fragile regex when extracting fields from tickets, invoices, or logs. Bind a **Pydantic `BaseModel`** directly to the chat model:

```python
class CreditTicket(BaseModel):
    category: Literal["refund", "card_block", "limit_increase", "faq"]
    order_or_card_ref: str
    urgency: Literal["low", "medium", "high"]

structured_llm = llm.with_structured_output(CreditTicket)
result: CreditTicket = structured_llm.invoke("Block my card ending 4421, stolen!")
```

- **Runnable file:** [`code/02_structured_output_banking.py`](./code/02_structured_output_banking.py)

---

## 2. Production RAG Pipeline (4 Stages)

```mermaid
flowchart LR
    D["1. Load Docs"] --> S["2. Split (RecursiveCharacterTextSplitter)"]
    S --> E["3. Embed & Index (VectorStore)"]
    E --> R["4. Retrieve Top-K -> Grounded Prompt -> LLM"]
```

1. **Chunking (`RecursiveCharacterTextSplitter`):** Splits on paragraphs → sentences → words while keeping `chunk_overlap` (e.g., `chunk_size=300, chunk_overlap=50`) so context isn't sliced mid-rule.
2. **Embeddings & Vector Store:**
   - *Local Dev / Learning:* `InMemoryVectorStore` (zero setup).
   - *Production:* `Chroma`, `FAISS`, `Qdrant`, or `pgvector`.
3. **Retrieval & Grounded Prompt:** Instruct the LLM to answer **only** from retrieved chunks and cite chunk IDs (`[DOC-1]`), returning `"Not covered in policy"` if missing.
- **Runnable file:** [`code/03_rag_chunking_vectorstore.py`](./code/03_rag_chunking_vectorstore.py)

---

## 3. Agentic RAG (`create_agent` + Retriever `@tool`)

Earlier in `01-langgraph`, we saw an ungrounded 7B model hallucinate *"Google ADK = Android Development Kit"*. Wrapping a RAG retriever as a `@tool` inside LangChain v1's **`create_agent`** fixes that: the agent dynamically queries your knowledge base before answering!

- **Runnable file:** [`code/04_langchain_v1_create_agent_rag.py`](./code/04_langchain_v1_create_agent_rag.py)
