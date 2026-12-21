# Walkthrough: `03_rag_chunking_vectorstore.py`

> **Code:** [`../code/03_rag_chunking_vectorstore.py`](../code/03_rag_chunking_vectorstore.py)

1. **Load & Split:** Splits 3 synthetic Apex Bank policy documents using `RecursiveCharacterTextSplitter(chunk_size=220, chunk_overlap=40)`.
2. **Index:** Stores chunks in `InMemoryVectorStore` (using a deterministic local hash embedding by default so `$0` retrieval works anywhere, or `OllamaEmbeddings` when configured).
3. **Retrieve + Answer:** `RunnableParallel(context=retriever | format_docs, question=RunnablePassthrough())` feeds top-2 chunks into the prompt; optional live LLM generates a cited answer (`[DOC-...]`).
