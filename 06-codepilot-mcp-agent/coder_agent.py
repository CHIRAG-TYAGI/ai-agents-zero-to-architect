"""Local ReAct coding agent with explicit human approval for every mutation."""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from mcp import Client
from mcp.client.stdio import StdioServerParameters
from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax

from llm_client import ChatCompletionResult, LLMClientError, ToolCall, chat_completions_stream


console = Console()
MAX_ITERATIONS = 8
DEFAULT_MODEL = "qwen3:8b"
MUTATING_TOOLS = {"apply_edit", "write_new_file", "run_command"}


def mcp_tools_to_openai(tools: list[Any]) -> list[dict[str, Any]]:
    converted: list[dict[str, Any]] = []
    for tool in tools:
        schema = getattr(tool, "input_schema", None) or getattr(tool, "inputSchema", {}) or {}
        if not isinstance(schema, dict):
            schema = {"type": "object", "properties": {}}
        converted.append({
            "type": "function",
            "function": {
                "name": getattr(tool, "name", ""),
                "description": getattr(tool, "description", "") or "",
                "parameters": schema,
            },
        })
    return converted


def _prune_old_tool_outputs(messages: list[dict[str, Any]], keep_turns: int = 4, limit: int = 900) -> None:
    """Truncate older tool outputs in place while retaining instructions/recent turns."""
    tool_turns = [i for i, message in enumerate(messages) if message.get("role") == "assistant" and message.get("tool_calls")]
    keep_from = tool_turns[-keep_turns] if len(tool_turns) > keep_turns else -1
    parent_turn = -1
    for index, message in enumerate(messages):
        if message.get("role") == "assistant" and message.get("tool_calls"):
            parent_turn = index
        if message.get("role") == "tool" and keep_from >= 0 and parent_turn >= 0 and parent_turn < keep_from:
            content = message.get("content")
            if isinstance(content, str) and len(content) > limit:
                message["content"] = content[:limit] + "\n[older tool output truncated]"


def _tool_result_text(result: Any) -> str:
    pieces: list[str] = []
    structured = getattr(result, "structured_content", None)
    if structured is not None:
        try:
            pieces.append(json.dumps(structured, ensure_ascii=False))
        except (TypeError, ValueError):
            pieces.append(str(structured))
    for item in getattr(result, "content", []) or []:
        text = getattr(item, "text", None)
        if isinstance(text, str):
            pieces.append(text)
    if not pieces:
        pieces.append("(tool returned no text)")
    text_result = "\n".join(pieces)
    if getattr(result, "is_error", False):
        return "Tool error: " + text_result
    return text_result


def _approval_summary(name: str, arguments: dict[str, Any]) -> tuple[str, str | None]:
    if name == "apply_edit":
        return f"Approve exact edit to {arguments.get('path', '(missing path)')}?", "diff"
    if name == "write_new_file":
        return f"Approve writing {arguments.get('path', '(missing path)')} ({len(str(arguments.get('content', '')))} characters)?", "content"
    if name == "run_command":
        return f"Approve command from workspace root (timeout {arguments.get('timeout_sec', 30)}s)?", "command"
    return f"Approve {name}?", None


def ask_approval(name: str, arguments: dict[str, Any], preview: str | None = None, prompt: Any = None) -> bool:
    prompt = prompt or console
    summary, detail = _approval_summary(name, arguments)
    console.print(Panel(summary, title="Human approval required", border_style="yellow"))
    if name == "apply_edit":
        diff_text = preview or "No diff was returned; the edit will not be approved without review."
        console.print(Syntax(diff_text, "diff", theme="ansi_dark", line_numbers=False))
    elif name == "write_new_file":
        console.print(Panel(str(arguments.get("content", "")), title=f"Exact content: {arguments.get('path', '')}", border_style="cyan"))
    elif name == "run_command":
        console.print(Syntax(str(arguments.get("command", "")), "bash", theme="ansi_dark"))
    answer = prompt.input("[y/n] Approve? ").strip().casefold()
    return answer in {"y", "yes"}


def declined_tool_result() -> str:
    return "User declined this action"


async def _preview_for_edit(client: Client, arguments: dict[str, Any]) -> str:
    try:
        result = await client.call_tool("preview_edit", arguments)
        return _tool_result_text(result)
    except Exception as exc:
        return f"Preview failed ({type(exc).__name__}); mutation blocked."


async def _call_tool(client: Client, tool_call: ToolCall) -> str:
    if tool_call.name not in {
        "list_files", "search_code", "read_file", "preview_edit",
        "apply_edit", "write_new_file", "run_command",
    }:
        return f"Tool error: unknown tool {tool_call.name!r}."
    arguments = tool_call.arguments
    if tool_call.name in MUTATING_TOOLS:
        preview = None
        if tool_call.name == "apply_edit":
            preview = await _preview_for_edit(client, arguments)
            if preview.startswith(("Path rejected:", "Input rejected:", "Operation failed (")):
                console.print(Panel(preview, title="Edit preview failed", border_style="red"))
                return "Tool error: edit preview failed; no change was made."
        if not ask_approval(tool_call.name, arguments, preview):
            return declined_tool_result()
    try:
        result = await client.call_tool(tool_call.name, arguments)
        return _tool_result_text(result)
    except Exception as exc:
        return f"Tool call failed ({type(exc).__name__})."


def _assistant_tool_calls(result: ChatCompletionResult) -> list[dict[str, Any]]:
    return [{
        "id": call.id,
        "type": "function",
        "function": {"name": call.name, "arguments": json.dumps(call.arguments, ensure_ascii=False)},
    } for call in result.tool_calls]


async def run_agent(workspace: Path, prompt_text: str, base_url: str, api_key: str | None, model: str) -> int:
    env = os.environ.copy()
    env["WORKSPACE_ROOT"] = str(workspace)
    server_path = Path(__file__).with_name("coder_mcp.py").resolve()
    params = StdioServerParameters(
        command=sys.executable,
        args=[str(server_path)],
        env=env,
        cwd=workspace,
    )
    system = (
        "You are a careful local coding agent. Use only the provided workspace MCP tools. "
        "Inspect relevant files with list_files/search_code/read_file before suggesting changes. "
        "Use preview_edit before any edit. The host requires a fresh human approval for every "
        "apply_edit, write_new_file, or run_command call; never claim an unapproved action succeeded. "
        "Use only verification commands accepted by run_command. After changes, verify with py_compile and pytest when appropriate. Explain results plainly. "
        "Never request or read secret files."
    )
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system},
        {"role": "user", "content": prompt_text},
    ]
    try:
        async with Client(params, read_timeout_seconds=120) as client:
            listed = await client.list_tools()
            tool_specs = mcp_tools_to_openai(listed.tools)
            if not tool_specs:
                console.print("MCP server exposed no tools.", style="red")
                return 2
            for turn in range(1, MAX_ITERATIONS + 1):
                _prune_old_tool_outputs(messages)
                try:
                    response = await chat_completions_stream(
                        base_url=base_url,
                        model=model,
                        messages=messages,
                        api_key=api_key,
                        tools=tool_specs,
                        temperature=0.1,
                    )
                except LLMClientError as exc:
                    console.print(f"LLM error: {exc}", style="red")
                    return 2
                usage = response.usage
                usage_text = ", ".join(f"{key}={value}" for key, value in usage.items()) or "usage unavailable"
                console.print(f"Turn {turn}/{MAX_ITERATIONS} · {response.latency_ms} ms · {usage_text}", style="dim")
                if not response.tool_calls:
                    if not response.content.strip():
                        console.print("LLM returned no final content or tool calls.", style="red")
                        return 2
                    console.print(Panel(response.content, title="Assistant", border_style="green"))
                    return 0
                assistant_message: dict[str, Any] = {"role": "assistant", "content": response.content or "", "tool_calls": _assistant_tool_calls(response)}
                messages.append(assistant_message)
                for call in response.tool_calls:
                    console.print(f"Tool: [bold]{call.name}[/bold]", style="cyan")
                    output = await _call_tool(client, call)
                    console.print(Panel(output[:12000], title=f"{call.name} result", border_style="blue"))
                    messages.append({"role": "tool", "tool_call_id": call.id, "content": output})
            console.print(f"Agent stopped after the {MAX_ITERATIONS}-turn limit.", style="yellow")
            return 1
    except Exception as exc:
        console.print(f"Agent/MCP failure ({type(exc).__name__}).", style="red")
        return 2


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    project_dir = Path(__file__).resolve().parent
    load_dotenv(project_dir / ".env", override=False)
    parser = argparse.ArgumentParser(description="Safe local CLI coding agent")
    parser.add_argument("--workspace", type=Path, default=Path(os.getenv("WORKSPACE_ROOT") or Path.cwd()), help="workspace root (default: WORKSPACE_ROOT or current directory)")
    parser.add_argument("prompt", nargs="+", help="task for the coding agent")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    workspace = args.workspace.expanduser().resolve()
    if not workspace.is_dir():
        console.print("Workspace must be an existing directory.", style="red")
        return 2
    base_url = os.getenv("LLM_BASE_URL", "").strip()
    if not base_url:
        console.print("Set LLM_BASE_URL in .env before starting the agent.", style="red")
        return 2
    model = os.getenv("LLM_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    api_key = os.getenv("LLM_API_KEY")
    return asyncio.run(run_agent(workspace, " ".join(args.prompt), base_url, api_key, model))


if __name__ == "__main__":
    raise SystemExit(main())