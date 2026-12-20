"""Shared CrewAI LLM loader for 03-crewai recipes.

Supports free local/Colab Ollama by default, or Google Gemini / OpenAI:
  LLM_PROVIDER=ollama  (default; set OLLAMA_BASE_URL for Colab tunnel)
  LLM_PROVIDER=gemini  (requires GOOGLE_API_KEY)
  LLM_PROVIDER=openai  (requires OPENAI_API_KEY)
"""

import os


def get_crewai_llm(temperature: float = 0.0):
    """Return a crewai.LLM instance configured via environment variables."""
    from crewai import LLM

    provider = os.getenv("LLM_PROVIDER", "ollama").lower()

    if provider == "ollama":
        model = os.getenv("OLLAMA_MODEL", "llama3.2")
        base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        model_name = model if model.startswith("ollama/") else f"ollama/{model}"
        kwargs = {"model": model_name, "base_url": base_url, "temperature": temperature}
        num_ctx = os.getenv("OLLAMA_NUM_CTX")
        if num_ctx:
            kwargs["num_ctx"] = int(num_ctx)
        return LLM(**kwargs)

    if provider == "gemini":
        model = os.getenv("GEMINI_MODEL", "gemini/gemini-2.5-flash")
        if not model.startswith("gemini/"):
            model = f"gemini/{model}"
        return LLM(model=model, temperature=temperature)

    if provider == "openai":
        model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        return LLM(model=model, temperature=temperature)

    raise ValueError(f"Unsupported LLM_PROVIDER: {provider!r}. Use ollama, gemini, or openai.")
