# LangChain LCEL + RAG Test UI (Port `8081`)

Interactive FastAPI + HTML dashboard for testing `04-langchain-lcel-rag/` in **Offline `$0` Mode** or **Live LLM Mode** (Ollama / Colab Tunnel / Gemini).

## Launch
```powershell
cd 04-langchain-lcel-rag
python -m uvicorn ui.server:app --host 127.0.0.1 --port 8081
# Open: http://127.0.0.1:8081
```
*(Optional: set `LLM_PROVIDER=ollama`, `OLLAMA_BASE_URL=https://<your-tunnel>.trycloudflare.com`, `OLLAMA_MODEL=qwen2.5:7b` before starting uvicorn if toggling Live LLM / Agentic RAG.)*
