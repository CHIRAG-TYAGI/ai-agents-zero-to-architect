"""Small OpenAI-compatible streaming client with explicit parse/error handling."""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any, AsyncIterator

import httpx


class LLMClientError(RuntimeError):
    """A request or streamed response from the configured LLM failed."""


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class ChatCompletionResult:
    content: str = ""
    reasoning: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: dict[str, int] = field(default_factory=dict)
    latency_ms: int = 0
    finish_reason: str | None = None


def _api_url(base_url: str) -> str:
    base = base_url.strip().rstrip("/")
    if not base:
        raise LLMClientError("LLM_BASE_URL is empty.")
    if base.endswith("/v1"):
        base = base[:-3]
    return f"{base}/v1/chat/completions"


def _usage(payload: Any) -> dict[str, int]:
    if not isinstance(payload, dict):
        return {}
    result: dict[str, int] = {}
    pairs = {
        "prompt_tokens": ("prompt_tokens", "input_tokens"),
        "completion_tokens": ("completion_tokens", "output_tokens"),
        "total_tokens": ("total_tokens",),
    }
    for target, keys in pairs.items():
        for key in keys:
            value = payload.get(key)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                result[target] = int(value)
                break
    return result


async def _event_data(lines: AsyncIterator[str]) -> AsyncIterator[str]:
    data_lines: list[str] = []
    async for line in lines:
        if line == "":
            if data_lines:
                yield "\n".join(data_lines)
                data_lines.clear()
            continue
        if line.startswith(":"):
            continue
        if line.startswith("data:"):
            value = line[5:]
            if value.startswith(" "):
                value = value[1:]
            data_lines.append(value)
    if data_lines:
        yield "\n".join(data_lines)


async def chat_completions_stream(
    *,
    base_url: str,
    model: str,
    messages: list[dict[str, Any]],
    api_key: str | None = None,
    tools: list[dict[str, Any]] | None = None,
    tool_choice: str = "auto",
    temperature: float = 0.1,
    timeout_sec: float = 120.0,
    http_client: httpx.AsyncClient | None = None,
) -> ChatCompletionResult:
    """Consume an OpenAI-compatible SSE chat completion and reassemble deltas.

    An externally supplied client is left open for callers/tests. The API key is
    sent only in the x-api-key header and is never included in raised messages.
    """
    url = _api_url(base_url)
    headers = {"Accept": "text/event-stream", "Content-Type": "application/json"}
    if api_key:
        headers["x-api-key"] = api_key
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = tool_choice
    started = time.perf_counter()
    own_client = http_client is None
    client = http_client or httpx.AsyncClient(timeout=httpx.Timeout(timeout_sec))
    result = ChatCompletionResult()
    tool_fragments: dict[int, dict[str, str]] = {}
    saw_json = False
    malformed = 0
    done_marker = False

    try:
        async with client.stream("POST", url, headers=headers, json=payload) as response:
            if response.is_error:
                raise LLMClientError(f"LLM returned HTTP {response.status_code}.")
            async for data in _event_data(response.aiter_lines()):
                if not data.strip():
                    continue
                if data.strip() == "[DONE]":
                    done_marker = True
                    break
                try:
                    chunk = json.loads(data)
                except (json.JSONDecodeError, TypeError):
                    malformed += 1
                    continue
                if not isinstance(chunk, dict):
                    malformed += 1
                    continue
                saw_json = True
                if chunk.get("error"):
                    raise LLMClientError("LLM returned an error event.")
                if "usage" in chunk:
                    result.usage.update(_usage(chunk.get("usage")))
                choices = chunk.get("choices")
                if not isinstance(choices, list):
                    continue
                for choice in choices:
                    if not isinstance(choice, dict):
                        continue
                    if isinstance(choice.get("finish_reason"), str):
                        result.finish_reason = choice["finish_reason"]
                    delta = choice.get("delta") or {}
                    if not isinstance(delta, dict):
                        continue
                    content = delta.get("content")
                    if isinstance(content, str):
                        result.content += content
                    elif isinstance(content, list):
                        for part in content:
                            if isinstance(part, dict) and isinstance(part.get("text"), str):
                                result.content += part["text"]
                    reasoning = delta.get("reasoning")
                    if reasoning is None:
                        reasoning = delta.get("reasoning_content")
                    if isinstance(reasoning, str):
                        result.reasoning += reasoning
                    calls = delta.get("tool_calls")
                    if isinstance(calls, list):
                        for call in calls:
                            if not isinstance(call, dict):
                                continue
                            index = call.get("index", 0)
                            if not isinstance(index, int) or index < 0:
                                continue
                            fragment = tool_fragments.setdefault(index, {"id": "", "name": "", "arguments": ""})
                            call_id = call.get("id")
                            if isinstance(call_id, str):
                                fragment["id"] += call_id
                            function = call.get("function") or {}
                            if isinstance(function, dict):
                                name = function.get("name")
                                args = function.get("arguments")
                                if isinstance(name, str):
                                    fragment["name"] += name
                                if isinstance(args, str):
                                    fragment["arguments"] += args
    except LLMClientError:
        raise
    except httpx.TimeoutException:
        raise LLMClientError("LLM request timed out.") from None
    except httpx.HTTPError as exc:
        raise LLMClientError(f"LLM connection failed ({type(exc).__name__}).") from None
    finally:
        if own_client:
            await client.aclose()

    result.latency_ms = int((time.perf_counter() - started) * 1000)
    for index in sorted(tool_fragments):
        fragment = tool_fragments[index]
        if not fragment["name"]:
            raise LLMClientError("LLM streamed a tool call without a function name.")
        raw_arguments = fragment["arguments"].strip() or "{}"
        try:
            arguments = json.loads(raw_arguments)
        except json.JSONDecodeError:
            raise LLMClientError(f"LLM streamed invalid JSON arguments for tool {fragment['name']}.") from None
        if not isinstance(arguments, dict):
            raise LLMClientError(f"LLM streamed non-object arguments for tool {fragment['name']}.")
        result.tool_calls.append(ToolCall(fragment["id"] or f"call_{index}", fragment["name"], arguments))

    if not saw_json:
        detail = f" ({malformed} malformed SSE event(s))" if malformed else ""
        raise LLMClientError(f"LLM stream contained no valid JSON response{detail}.")
    if not done_marker:
        raise LLMClientError("LLM stream ended before [DONE] marker.")
    if not result.content and not result.reasoning and not result.tool_calls and not result.usage:
        raise LLMClientError("LLM stream ended without content, tool calls, or token usage.")
    return result