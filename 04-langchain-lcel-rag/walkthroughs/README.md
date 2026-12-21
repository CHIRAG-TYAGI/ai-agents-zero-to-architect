# 04-langchain-lcel-rag — Step-by-Step Code Walkthroughs

| Script | Walkthrough | Pattern Covered |
| :--- | :--- | :--- |
| [`01_lcel_runnable_pipeline.py`](../code/01_lcel_runnable_pipeline.py) | [01_lcel_runnable_pipeline.md](./01_lcel_runnable_pipeline.md) | LCEL `\|`, `RunnableParallel`, `.invoke()`, `.batch()` (no LLM needed) |
| [`02_structured_output_banking.py`](../code/02_structured_output_banking.py) | [02_structured_output_banking.md](./02_structured_output_banking.md) | `.with_structured_output(Pydantic)` ticket extraction |
| [`03_rag_chunking_vectorstore.py`](../code/03_rag_chunking_vectorstore.py) | [03_rag_chunking_vectorstore.md](./03_rag_chunking_vectorstore.md) | `RecursiveCharacterTextSplitter` + `InMemoryVectorStore` + RAG |
| [`04_langchain_v1_create_agent_rag.py`](../code/04_langchain_v1_create_agent_rag.py) | [04_langchain_v1_create_agent_rag.md](./04_langchain_v1_create_agent_rag.md) | LangChain `1.x` `create_agent` + RAG `@tool` |
