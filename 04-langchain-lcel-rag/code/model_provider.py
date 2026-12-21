"""Shared LLM loader for 04-langchain-lcel-rag recipes.

Supports free local/Colab Ollama by default, or Gemini / OpenAI via env vars:
  LLM_PROVIDER=ollama  (default; optional OLLAMA_BASE_URL & OLLAMA_NUM_CTX)
  LLM_PROVIDER=gemini  (requires GOOGLE_API_KEY)
  LLM_PROVIDER=openai  (requires OPENAI_API_KEY)
"""

import os


def get_llm(temperature: float = 0.0):
    provider = os.getenv("LLM_PROVIDER", "ollama").lower()

    if provider == "ollama":
        from langchain_ollama import ChatOllama

        kwargs = {"model": os.getenv("OLLAMA_MODEL", "llama3.2"), "temperature": temperature}
        if os.getenv("OLLAMA_BASE_URL"):
            kwargs["base_url"] = os.getenv("OLLAMA_BASE_URL")
        if os.getenv("OLLAMA_NUM_CTX"):
            kwargs["num_ctx"] = int(os.getenv("OLLAMA_NUM_CTX"))
        return ChatOllama(**kwargs)

    if provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"), temperature=temperature)

    if provider == "openai":
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=temperature)

    raise ValueError(f"Unsupported LLM_PROVIDER: {provider!r}")
