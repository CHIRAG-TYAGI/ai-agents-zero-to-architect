"""Local-only FastAPI Web IDE for the existing MCP coding agent."""
from __future__ import annotations

import asyncio
import ipaddress
import json
import os
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, AsyncIterator, Callable
from urllib.parse import urlsplit

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import coder_mcp
from coder_agent import MAX_ITERATIONS, _assistant_tool_calls, _prune_old_tool_outputs, _tool_result_text, mcp_tools_to_openai
from llm_client import LLMClientError, ToolCall, chat_completions_stream

PROJECT_DIR = Path(__file__).resolve().parent
load_dotenv(PROJECT_DIR / ".env", override=False)
STATIC_DIR = PROJECT_DIR / "static"
DEFAULT_MODEL = "qwen3:8b"
MUTATING_TOOLS = {"apply_edit", "write_new_file", "run_command"}
PREVIEW_ERRORS = ("Path rejected:", "Input rejected:", "Operation failed (")

app = FastAPI(title="Mini Coder Web IDE", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
run_lock = asyncio.Lock()


@dataclass
class PendingApproval:
    event: asyncio.Event
    approved: bool | None = None
    created_at: float = field(default_factory=time.monotonic)


pending_approvals: dict[tuple[str, str], PendingApproval] = {}
pending_lock = asyncio.Lock()


class WorkspaceRequest(BaseModel):
    path: str = Field(min_length=1, max_length=2048)


class ChatRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=20000)
    history: list[dict[str, Any]] = Field(default_factory=list, max_length=80)


class ApprovalRequest(BaseModel):
    run_id: str = Field(min_length=1, max_length=100)
    approval_id: str = Field(min_length=1, max_length=100)
    approved: bool


def _model_name() -> str:
    return os.getenv("LLM_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL


def _safe_endpoint(base_url: str) -> str | None:
    """Reject credential-bearing/non-HTTP URLs and unsafe literal IP targets."""
    try:
        parts = urlsplit(base_url.strip())
        if parts.scheme not in {"http", "https"} or not parts.hostname or parts.username or parts.password:
            return None
        if parts.query or parts.fragment:
            return None
        host = parts.hostname.casefold()
        if parts.scheme == "http" and host not in {"localhost", "127.0.0.1", "::1"}:
            return None
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None
        if address is not None and not (address.is_global or address.is_loopback):
            return None
        return base_url.strip().rstrip("/")
    except (ValueError, UnicodeError):
        return None


async def _check_llm_endpoint(base_url: str) -> str:
    safe_url = _safe_endpoint(base_url)
    if not safe_url:
        return "not_configured" if not base_url.strip() else "invalid_url"
    try:
        async with httpx.AsyncClient(timeout=5.0, follow_redirects=False) as client:
            for probe_path in ("/health", "/api/tags"):
                response = await client.get(f"{safe_url}{probe_path}")
                if response.is_success:
                    return "connected"
                if response.status_code in {401, 403}:
                    return "auth_required"
        return "unavailable"
    except (httpx.HTTPError, OSError):
        return "unreachable"


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html", media_type="text/html; charset=utf-8")


@app.get("/api/health")
async def health() -> dict[str, Any]:
    base_url = os.getenv("LLM_BASE_URL", "").strip()
    status = await _check_llm_endpoint(base_url)
    return {
        "llm_status": status,
        "model": _model_name(),
        "workspace_root": str(coder_mcp.WORKSPACE_ROOT),
    }


@app.post("/api/workspace")
async def switch_workspace(body: WorkspaceRequest) -> dict[str, str]:
    if run_lock.locked():
        raise HTTPException(status_code=409, detail="A task is running; wait for it to finish before changing workspace.")
    try:
        async with run_lock:
            root = coder_mcp.set_workspace_root(Path(body.path).expanduser())
    except coder_mcp.PathSecurityError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None
    return {"workspace_root": str(root)}


@app.get("/api/files")
async def files() -> dict[str, Any]:
    listing = await asyncio.to_thread(coder_mcp.list_files_impl, ".", 5)
    if listing.startswith(PREVIEW_ERRORS):
        return {"files": [], "error": listing}
    values = [item for item in listing.splitlines() if item and item != "." and not item.startswith("(")]
    return {"files": values}


@app.get("/api/file")
async def read_workspace_file(path: str, start_line: int = 1, end_line: int = 300) -> dict[str, str]:
    result = await asyncio.to_thread(coder_mcp.read_file_impl, path, start_line, end_line)
    if result.startswith(PREVIEW_ERRORS):
        raise HTTPException(status_code=400, detail=result)
    return {"path": path, "content": result}


def _event(name: str, run_id: str, **payload: Any) -> str:
    data = {"run_id": run_id, **payload}
    return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False, separators=(',', ':'))}\n\n"


def _clean_history(history: list[dict[str, Any]]) -> list[dict[str, str]]:
    cleaned: list[dict[str, str]] = []
    for item in history[-60:]:
        role = item.get("role")
        content = item.get("content")
        if role in {"user", "assistant"} and isinstance(content, str):
            cleaned.append({"role": role, "content": content[:20000]})
    return cleaned


def _tool_impl(name: str) -> Callable[..., str] | None:
    return {
        "list_files": coder_mcp.list_files_impl,
        "search_code": coder_mcp.search_code_impl,
        "read_file": coder_mcp.read_file_impl,
        "preview_edit": coder_mcp.preview_edit_impl,
        "apply_edit": coder_mcp.apply_edit_impl,
        "write_new_file": coder_mcp.write_new_file_impl,
        "run_command": coder_mcp.run_command_impl,
    }.get(name)


async def _execute_tool(name: str, arguments: dict[str, Any]) -> str:
    implementation = _tool_impl(name)
    if implementation is None:
        return f"Tool error: unknown tool {name}."
    try:
        return await asyncio.to_thread(implementation, **arguments)
    except Exception as exc:
        return f"Tool call failed ({type(exc).__name__})."


async def _request_approval(
    run_id: str,
    approval_id: str,
    tool_name: str,
    arguments: dict[str, Any],
    detail: str,
    detail_type: str,
) -> AsyncIterator[str]:
    key = (run_id, approval_id)
    pending = PendingApproval(asyncio.Event())
    async with pending_lock:
        pending_approvals[key] = pending
    try:
        yield _event(
            "approval_required", run_id, approval_id=approval_id, tool=tool_name,
            arguments=arguments, detail=detail, detail_type=detail_type,
        )
        try:
            await asyncio.wait_for(pending.event.wait(), timeout=300)
        except asyncio.TimeoutError:
            pending.approved = False
        yield _event("approval_resolved", run_id, approval_id=approval_id, approved=bool(pending.approved))
    finally:
        async with pending_lock:
            pending_approvals.pop(key, None)


@app.post("/api/approve")
async def approve(body: ApprovalRequest) -> dict[str, Any]:
    key = (body.run_id, body.approval_id)
    async with pending_lock:
        pending = pending_approvals.get(key)
        if pending is None:
            raise HTTPException(status_code=404, detail="Approval is no longer pending.")
        if pending.approved is not None:
            raise HTTPException(status_code=409, detail="Approval has already been resolved.")
        pending.approved = body.approved
        pending.event.set()
    return {"ok": True, "approved": body.approved}


async def _stream_run(body: ChatRequest, run_id: str) -> AsyncIterator[str]:
    base_url = os.getenv("LLM_BASE_URL", "").strip()
    safe_url = _safe_endpoint(base_url)
    if not safe_url:
        yield _event("error", run_id, message="LLM_BASE_URL is missing or is not a safe HTTP(S) endpoint.")
        yield _event("done", run_id)
        return
    model = _model_name()
    api_key = os.getenv("LLM_API_KEY")
    system = (
        "You are Mini Coder, a careful local coding agent. Use only the provided workspace tools. "
        "Inspect relevant files before suggesting changes. Use preview_edit before edits. "
        "The UI requires a fresh human approval for apply_edit, write_new_file, and run_command. "
        "Never claim an unapproved action succeeded. Use only the run_command verification allowlist. "
        "After changes, verify with py_compile and pytest when appropriate. Never request or read secret files."
    )
    messages: list[dict[str, Any]] = [{"role": "system", "content": system}]
    messages.extend(_clean_history(body.history))
    messages.append({"role": "user", "content": body.prompt.strip()})
    try:
        tools = mcp_tools_to_openai(await coder_mcp.server.list_tools())
        if not tools:
            yield _event("error", run_id, message="Workspace MCP server exposed no tools.")
            yield _event("done", run_id)
            return
        for turn in range(1, MAX_ITERATIONS + 1):
            _prune_old_tool_outputs(messages)
            yield _event("turn_start", run_id, turn=turn, max_turns=MAX_ITERATIONS)
            try:
                response = await chat_completions_stream(
                    base_url=safe_url,
                    model=model,
                    messages=messages,
                    api_key=api_key,
                    tools=tools,
                    temperature=0.1,
                )
            except LLMClientError as exc:
                yield _event("error", run_id, message=str(exc))
                yield _event("done", run_id)
                return

            if response.reasoning:
                yield _event("reasoning", run_id, turn=turn, content=response.reasoning)
            usage = {"latency_ms": response.latency_ms, **response.usage}
            yield _event("usage", run_id, turn=turn, **usage)

            if not response.tool_calls:
                if not response.content.strip():
                    yield _event("error", run_id, message="LLM returned no final answer or tool call.")
                else:
                    yield _event("answer", run_id, content=response.content, turn=turn)
                yield _event("done", run_id)
                return

            messages.append({
                "role": "assistant",
                "content": response.content or "",
                "tool_calls": _assistant_tool_calls(response),
            })
            for call in response.tool_calls:
                yield _event("tool_call", run_id, turn=turn, tool=call.name, tool_call_id=call.id, arguments=call.arguments)
                output: str
                if call.name in MUTATING_TOOLS:
                    detail_type = "command" if call.name == "run_command" else "content" if call.name == "write_new_file" else "diff"
                    detail = str(call.arguments.get("command", "")) if detail_type == "command" else str(call.arguments.get("content", "")) if detail_type == "content" else ""
                    if call.name == "apply_edit":
                        detail = await asyncio.to_thread(coder_mcp.preview_edit_impl, **call.arguments)
                        if detail.startswith(PREVIEW_ERRORS):
                            output = f"Tool error: edit preview failed; no change was made. {detail}"
                            yield _event("tool_result", run_id, turn=turn, tool=call.name, tool_call_id=call.id, output=output, is_error=True)
                            messages.append({"role": "tool", "tool_call_id": call.id, "content": output})
                            continue
                    approval_id = uuid.uuid4().hex
                    approved: bool | None = None
                    async for approval_event in _request_approval(run_id, approval_id, call.name, call.arguments, detail, detail_type):
                        yield approval_event
                        if approval_event.startswith("event: approval_resolved"):
                            try:
                                resolved = json.loads(approval_event.split("data: ", 1)[1].split("\n", 1)[0])
                                approved = bool(resolved.get("approved"))
                            except (ValueError, IndexError, TypeError):
                                approved = False
                    if not approved:
                        output = "User declined this action"
                    elif call.name == "apply_edit":
                        fresh_preview = await asyncio.to_thread(coder_mcp.preview_edit_impl, **call.arguments)
                        if fresh_preview != detail:
                            output = "Tool error: target changed after approval; no change was made. Please preview the edit again."
                        else:
                            output = await _execute_tool(call.name, call.arguments)
                    else:
                        output = await _execute_tool(call.name, call.arguments)
                else:
                    output = await _execute_tool(call.name, call.arguments)
                yield _event("tool_result", run_id, turn=turn, tool=call.name, tool_call_id=call.id, output=output, is_error=output.startswith(("Tool error:", "Path rejected:", "Input rejected:")))
                messages.append({"role": "tool", "tool_call_id": call.id, "content": output})
        yield _event("error", run_id, message=f"Agent stopped after the {MAX_ITERATIONS}-turn limit.")
        yield _event("done", run_id)
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        yield _event("error", run_id, message=f"Agent/Web IDE failed ({type(exc).__name__}).")
        yield _event("done", run_id)


@app.post("/api/chat/stream")
async def chat_stream(body: ChatRequest) -> StreamingResponse:
    if run_lock.locked():
        raise HTTPException(status_code=409, detail="Another task is already running.")
    await run_lock.acquire()
    run_id = uuid.uuid4().hex

    async def generate() -> AsyncIterator[str]:
        try:
            async for chunk in _stream_run(body, run_id):
                yield chunk
        finally:
            async with pending_lock:
                for key in [key for key in pending_approvals if key[0] == run_id]:
                    pending_approvals.pop(key, None)
            run_lock.release()

    return StreamingResponse(generate(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


if __name__ == "__main__":
    import argparse
    import uvicorn

    parser = argparse.ArgumentParser(description="Mini Coder local Web IDE")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8085)
    args = parser.parse_args()
    uvicorn.run("coder_web:app", host=args.host, port=args.port, reload=False)