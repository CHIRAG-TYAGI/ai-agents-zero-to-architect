"""Shared ADK model & runtime helper for 02-google-adk recipes.

Supports free local/Colab Ollama via LiteLlm by default, or Google Gemini:
  LLM_PROVIDER=ollama  (default; set OLLAMA_BASE_URL for Colab/remote tunnel)
  LLM_PROVIDER=gemini  (requires GOOGLE_API_KEY)
"""

import os


def get_adk_model():
    """Return a model object or model string compatible with ADK LlmAgent."""
    provider = os.getenv("LLM_PROVIDER", "ollama").lower()

    if provider == "ollama":
        from google.adk.models.lite_llm import LiteLlm

        model = os.getenv("OLLAMA_MODEL", "llama3.2")
        base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        # ollama_chat/<model> ensures LiteLLM sends chat-formatted messages cleanly
        model_name = model if model.startswith(("ollama_chat/", "ollama/")) else f"ollama_chat/{model}"
        kwargs = {"model": model_name, "api_base": base_url}
        num_ctx = os.getenv("OLLAMA_NUM_CTX")
        if num_ctx:
            kwargs["num_ctx"] = int(num_ctx)
        return LiteLlm(**kwargs)

    if provider == "gemini":
        return os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    raise ValueError(f"Unsupported LLM_PROVIDER: {provider!r}. Use ollama or gemini.")
