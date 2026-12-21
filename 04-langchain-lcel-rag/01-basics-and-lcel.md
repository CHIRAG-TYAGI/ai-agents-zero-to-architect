# 01 — LangChain v1 Basics & LCEL (LangChain Expression Language)

> How **LangChain v1 (`1.x`)** works: standardized model interfaces, the **Runnable** protocol, and **LCEL (`|`)** pipelines for composable, streamable GenAI & Agentic workflows.

---

## 1. Where LangChain Fits vs. LangGraph

| Layer | Purpose | Key Primitives |
| :--- | :--- | :--- |
| **LangChain Core (`langchain-core`)** | Model/tool/retriever interfaces & LCEL composition | `ChatModel`, `@tool`, `Runnable`, `ChatPromptTemplate`, `OutputParser` |
| **LangChain (`langchain 1.x`)** | High-level RAG building blocks & `create_agent` | `create_agent`, splitters, loaders, middleware |
| **LangGraph** | Stateful cyclic graph runtime & durable checkpoints | `StateGraph`, `ToolNode`, `InMemorySaver`, `interrupt()` |

> **Mental Model:** **LangChain** builds the *blocks* (prompts, structured output, RAG retrievers, model adapters); **LangGraph** orchestrates *complex multi-step loops and state* across those blocks.

---

## 2. The Runnable Protocol & LCEL (`|`)

Every LangChain component (`ChatPromptTemplate`, `ChatOllama`, `StrOutputParser`, `Retriever`) implements the **`Runnable`** interface, exposing:
- `.invoke(input)` / `.ainvoke(input)` — single call
- `.batch(inputs)` / `.abatch(inputs)` — parallel batching
- `.stream(input)` / `.astream(input)` — token/chunk streaming

Using the pipe operator (`|`), you compose them into a **`RunnableSequence`**:

```mermaid
flowchart LR
    IN["Input Dict {'topic': ...}"] --> P["ChatPromptTemplate"]
    P --> M["ChatModel (Ollama / Gemini)"]
    M --> O["StrOutputParser"]
    O --> OUT["Clean String"]
```

### Parallel Fan-Out with `RunnableParallel`
To run two steps concurrently on the same input (e.g., **retrieve policy docs** AND **format user question**):
```python
chain = RunnableParallel(
    context=retriever | format_docs,
    question=RunnablePassthrough(),
) | prompt | llm | StrOutputParser()
```

---

## 3. Zero-Cost Check (No API Key Required!)
Run [`code/01_lcel_runnable_pipeline.py`](./code/01_lcel_runnable_pipeline.py) to execute `RunnableLambda`, `RunnableParallel`, `.invoke()`, and `.batch()` locally with **zero LLM cost** (plus optional live Ollama/Gemini mode).
