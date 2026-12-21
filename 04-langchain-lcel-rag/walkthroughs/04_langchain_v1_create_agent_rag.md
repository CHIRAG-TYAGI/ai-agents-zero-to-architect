# Walkthrough: `04_langchain_v1_create_agent_rag.py`

> **Code:** [`../code/04_langchain_v1_create_agent_rag.py`](../code/04_langchain_v1_create_agent_rag.py)

1. **Setup:** Builds the Apex Bank policy `InMemoryVectorStore` retriever and wraps it inside `@tool def search_bank_policy(query: str) -> str`.
2. **Agent Creation:** Calls `langchain.agents.create_agent(model=llm, tools=[search_bank_policy], system_prompt=...)` (LangChain `1.x`).
3. **Execution:** Agent calls `search_bank_policy` to look up exact annual fee (`INR 2,999`) and CIBIL threshold (`750`) instead of guessing from memory. *(Requires tool-capable model like `qwen2.5:7b` / `llama3.2` / Gemini.)*
