import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import coder_mcp
import coder_web
from llm_client import ChatCompletionResult


@pytest.fixture
def web_client(tmp_path, monkeypatch):
    original_root = coder_mcp.WORKSPACE_ROOT
    root = tmp_path / "workspace"
    root.mkdir()
    coder_mcp.set_workspace_root(root)
    monkeypatch.setenv("LLM_BASE_URL", "https://example.test")
    monkeypatch.setenv("LLM_MODEL", "qwen-test")
    with TestClient(coder_web.app) as client:
        yield client, root
    coder_mcp.set_workspace_root(original_root)
    coder_web.pending_approvals.clear()




def test_root_serves_local_ui_assets(web_client):
    client, _root = web_client
    page = client.get("/")
    script = client.get("/static/app.js")
    styles = client.get("/static/styles.css")
    assert page.status_code == script.status_code == styles.status_code == 200
    assert "Theme switcher" in page.text
    assert 'data-theme="linear-dark"' in page.text
    assert "tokyo-night" in styles.text and "github-light" in styles.text
    assert "approval_required" in script.text and "/api/approve" in script.text
    assert "exportChat" in page.text and "downloadArtifact" in page.text
    assert "openFiles" in page.text and '<aside class="sidebar">' not in page.text
    assert "buildArtifactBlock" in script.text and "renderRichMarkdown" in script.text


def test_check_llm_endpoint_prefers_health_and_falls_back_to_ollama_tags(monkeypatch):
    import httpx

    seen_paths = []

    def handler(request):
        seen_paths.append(request.url.path)
        if request.url.path == "/health":
            return httpx.Response(404)
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": []})
        return httpx.Response(500)

    class MockAsyncClient(httpx.AsyncClient):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = httpx.MockTransport(handler)
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(coder_web.httpx, "AsyncClient", MockAsyncClient)
    status = asyncio.run(coder_web._check_llm_endpoint("https://example.test"))
    assert status == "connected"
    assert seen_paths == ["/health", "/api/tags"]
def test_health_reports_status_model_and_workspace_without_key(web_client, monkeypatch):
    client, root = web_client
    async def fake_check(_base_url):
        return "connected"
    monkeypatch.setattr(coder_web, "_check_llm_endpoint", fake_check)
    monkeypatch.setenv("LLM_API_KEY", "test-secret-never-return-this")
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"llm_status": "connected", "model": "qwen-test", "workspace_root": str(root)}
    assert "test-secret" not in response.text


def test_workspace_switch_validation_and_active_root(web_client):
    client, root = web_client
    missing = root / "does-not-exist"
    response = client.post("/api/workspace", json={"path": str(missing)})
    assert response.status_code == 400
    assert coder_mcp.WORKSPACE_ROOT == root
    target = root.parent / "other-workspace"
    target.mkdir()
    response = client.post("/api/workspace", json={"path": str(target)})
    assert response.status_code == 200
    assert Path(response.json()["workspace_root"]) == target.resolve()
    assert coder_mcp.WORKSPACE_ROOT == target.resolve()


def test_files_and_numbered_file_read_use_existing_sandbox(web_client):
    client, root = web_client
    source = root / "sample.py"
    source.write_text("alpha\nbeta\ngamma\n", encoding="utf-8")
    (root / ".env.secret").write_text("hidden", encoding="utf-8")
    (root / ".pytest_cache").mkdir()
    (root / ".pytest_cache" / "CACHEDIR.TAG").write_text("cache", encoding="utf-8")
    files = client.get("/api/files")
    assert files.status_code == 200
    assert "sample.py" in files.json()["files"]
    assert "." not in files.json()["files"]
    assert not any(".env" in item or ".pytest_cache" in item for item in files.json()["files"])
    read = client.get("/api/file", params={"path": "sample.py", "start_line": 2, "end_line": 3})
    assert read.status_code == 200
    assert read.json()["content"] == "2: beta\n3: gamma"
    blocked = client.get("/api/file", params={"path": ".env.secret"})
    assert blocked.status_code == 400


def test_chat_stream_emits_answer_and_usage_with_mocked_llm(web_client, monkeypatch):
    client, _root = web_client
    async def fake_chat(**kwargs):
        assert kwargs["tools"]
        assert kwargs["temperature"] == 0.1
        return ChatCompletionResult(content="Repository looks healthy.", usage={"prompt_tokens": 9, "completion_tokens": 5}, latency_ms=42)
    monkeypatch.setattr(coder_web, "chat_completions_stream", fake_chat)
    response = client.post("/api/chat/stream", json={"prompt": "Inspect the project", "history": []})
    assert response.status_code == 200
    assert "event: turn_start" in response.text
    assert '"latency_ms":42' in response.text
    assert "event: answer" in response.text
    assert "Repository looks healthy." in response.text
    assert "event: done" in response.text


def test_approve_and_reject_resolve_pending_events(web_client):
    client, _root = web_client
    approve_event = asyncio.Event()
    reject_event = asyncio.Event()
    approve_key = ("run-a", "approval-yes")
    reject_key = ("run-b", "approval-no")
    coder_web.pending_approvals[approve_key] = coder_web.PendingApproval(approve_event)
    coder_web.pending_approvals[reject_key] = coder_web.PendingApproval(reject_event)

    approved = client.post("/api/approve", json={"run_id": "run-a", "approval_id": "approval-yes", "approved": True})
    rejected = client.post("/api/approve", json={"run_id": "run-b", "approval_id": "approval-no", "approved": False})
    assert approved.status_code == 200 and approved.json()["approved"] is True
    assert rejected.status_code == 200 and rejected.json()["approved"] is False
    assert approve_event.is_set() and reject_event.is_set()
    assert coder_web.pending_approvals[approve_key].approved is True
    assert coder_web.pending_approvals[reject_key].approved is False


def test_unknown_approval_cannot_execute(web_client):
    client, _root = web_client
    response = client.post("/api/approve", json={"run_id": "missing", "approval_id": "missing", "approved": True})
    assert response.status_code == 404

def test_stream_rejection_sends_exact_decline_result_to_model(web_client, monkeypatch):
    client, _root = web_client
    calls = 0
    async def fake_chat(**kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            from llm_client import ToolCall
            return ChatCompletionResult(tool_calls=[ToolCall("call-1", "run_command", {"command": "pytest -q"})], usage={"prompt_tokens": 1}, latency_ms=5)
        assert kwargs["messages"][-1]["content"] == "User declined this action"
        return ChatCompletionResult(content="No command was run.", usage={"prompt_tokens": 2}, latency_ms=4)

    async def should_not_execute(_name, _arguments):
        raise AssertionError("rejected tool must not execute")

    monkeypatch.setattr(coder_web, "chat_completions_stream", fake_chat)
    monkeypatch.setattr(coder_web, "_execute_tool", should_not_execute)

    async def run():
        chunks = []
        async for frame in coder_web._stream_run(coder_web.ChatRequest(prompt="test"), "run-reject"):
            chunks.append(frame)
            if frame.startswith("event: approval_required"):
                pending = coder_web.pending_approvals[("run-reject", frame.split('"approval_id":"', 1)[1].split('"', 1)[0])]
                pending.approved = False
                pending.event.set()
        return chunks

    frames = asyncio.run(run())
    joined = "".join(frames)
    assert "event: approval_required" in joined
    assert '"detail":"pytest -q"' in joined
    assert '"approved":false' in joined
    assert '"output":"User declined this action"' in joined
    assert "No command was run." in joined