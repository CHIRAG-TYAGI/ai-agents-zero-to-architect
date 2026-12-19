"""Shared LLM loader for 01-langgraph recipes.

Supports free local Ollama by default, or Gemini / OpenAI via env vars:
  LLM_PROVIDER=ollama  (default, $0 local; requires `ollama pull llama3.2`)
  LLM_PROVIDER=gemini  (requires GOOGLE_API_KEY; provider pricing/quotas apply)
  LLM_PROVIDER=openai  (requires OPENAI_API_KEY)
"""

import os


def get_llm(temperature: float = 0.0):
    """Return a LangChain chat model configured by LLM_PROVIDER."""
    provider = os.getenv("LLM_PROVIDER", "ollama").lower()

    if provider == "ollama":
        from langchain_ollama import ChatOllama

        model = os.getenv("OLLAMA_MODEL", "llama3.2")
        return ChatOllama(model=model, temperature=temperature)

    if provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        return ChatGoogleGenerativeAI(model=model, temperature=temperature)

    if provider == "openai":
        from langchain_openai import ChatOpenAI

        model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        return ChatOpenAI(model=model, temperature=temperature)

    raise ValueError(f"Unsupported LLM_PROVIDER: {provider!r}. Use ollama, gemini, or openai.")
