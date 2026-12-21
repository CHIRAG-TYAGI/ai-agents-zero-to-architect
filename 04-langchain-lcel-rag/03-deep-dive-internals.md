# 03 — LangChain Deep-Dive Internals & Production Failure Modes

> Under the hood of LCEL Runnables, `create_agent` (LangChain `1.x`), and why RAG pipelines fail in production.

---

## 1. LCEL Internals: `RunnableConfig` & Streaming

Every `Runnable` accepts a `config: RunnableConfig` dict carrying:
- `callbacks`: Tracing hooks (LangSmith, OpenTelemetry, Langfuse) automatically propagated down nested `|` chains.
- `max_concurrency`: Caps parallel threads during `.batch()` or `RunnableParallel` (prevents overwhelming local Ollama or hitting API rate limits!).
- `tags` / `metadata`: Filterable observability tags (`{"env": "prod", "tenant": "retail_bank"}`).

---

## 2. How `langchain.agents.create_agent` (`1.x`) Works

In LangChain `1.x`, `create_agent(model=..., tools=[...], system_prompt=...)` compiles directly into a **LangGraph `CompiledStateGraph`** under the hood:
- You get LangChain's clean single-call ergonomics *and* LangGraph's checkpointer (`checkpointer=InMemorySaver()`), streaming, and middleware hooks.
- When you outgrow a single ReAct loop (needing custom parallel fan-out, subgraphs, or multi-stage deterministic routing), drop down to explicit `StateGraph` (`01-langgraph/`).

---

## 3. Common RAG & Structured Output Failure Modes (& Fixes)

1. **Chunk Boundary Split:** Splitting right between *"Refund allowed within"* and *"30 days"* causes wrong answers.
   - *Fix:* Use `RecursiveCharacterTextSplitter` with `15–20%` `chunk_overlap`, or parent-document retrieval.
2. **Semantic Retrieval Misses Exact IDs (`ORD-101`, `IFSC`, `M54.5`):** Dense embeddings blur exact alphanumeric codes.
   - *Fix:* Use **Hybrid Search** (BM25/keyword + dense vector + Reciprocal Rank Fusion).
3. **Small Model `.with_structured_output()` Fails:** Some local models lack native tool/JSON-schema binding.
   - *Fix:* Use `method="json_mode"` or fallback `PydanticOutputParser` + retry wrapper.
4. **Silent Hallucination When Context Doesn't Contain Answer:**
   - *Fix:* Require explicit abstention (`"If not present in context, reply INSUFFICIENT_CONTEXT"`) and add a post-generation faithfulness/citation check.
