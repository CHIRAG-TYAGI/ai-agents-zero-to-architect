"""Shared CrewAI LLM loader for the Banking Capstone."""

import os


def get_crewai_llm(temperature: float = 0.0):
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
        return LLM(model=model if model.startswith("gemini/") else f"gemini/{model}", temperature=temperature)
    if provider == "openai":
        return LLM(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=temperature)
    raise ValueError(f"Unsupported LLM_PROVIDER: {provider!r}")
