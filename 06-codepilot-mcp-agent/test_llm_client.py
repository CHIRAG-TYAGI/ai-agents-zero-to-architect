import asyncio
import json

import httpx
import pytest

from llm_client import LLMClientError, chat_completions_stream


def sse(*chunks):
    return "".join("data: " + (chunk if isinstance(chunk, str) else json.dumps(chunk)) + "\n\n" for chunk in chunks).encode()


def run(coro):
    return asyncio.run(coro)


def test_reassembles_content_reasoning_tool_arguments_and_usage():
    body = sse(
        {"choices": [{"delta": {"content": "Hello ", "reasoning": "Think "}}]},
        {"choices": [{"delta": {"tool_calls": [{"index": 0, "id": "call_", "function": {"name": "search_", "arguments": '{"pattern":'}}]}}]},
        {"choices": [{"delta": {"content": "there", "reasoning": "carefully", "tool_calls": [{"index": 0, "id": "1", "function": {"name": "code", "arguments": '"x"}'}}]}, "finish_reason": "tool_calls"}]},
        {"choices": [], "usage": {"prompt_tokens": 11, "completion_tokens": 7, "total_tokens": 18}},
        "[DONE]",
    )
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["key"] = request.headers.get("x-api-key")
        seen["authorization"] = request.headers.get("authorization")
        payload = json.loads(request.content)
        seen["payload"] = payload
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=body)

    async def test():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await chat_completions_stream(base_url="https://example.test", model="qwen3:8b", messages=[{"role": "user", "content": "hi"}], api_key="not-a-real-key", http_client=client)

    result = run(test())
    assert result.content == "Hello there"
    assert result.reasoning == "Think carefully"
    assert result.tool_calls[0].id == "call_1"
    assert result.tool_calls[0].name == "search_code"
    assert result.tool_calls[0].arguments == {"pattern": "x"}
    assert result.usage == {"prompt_tokens": 11, "completion_tokens": 7, "total_tokens": 18}
    assert seen["url"] == "https://example.test/v1/chat/completions"
    assert seen["key"] == "not-a-real-key" and seen["authorization"] is None
    assert seen["payload"]["stream"] is True
    assert seen["payload"]["stream_options"] == {"include_usage": True}


def test_skips_empty_and_malformed_events_but_requires_valid_response():
    body = b"\n: comment\n\ndata: {bad json\n\ndata: [DONE]\n\n"
    async def test():
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda request: httpx.Response(200, content=body))) as client:
            return await chat_completions_stream(base_url="https://example.test", model="m", messages=[], http_client=client)
    with pytest.raises(LLMClientError, match="malformed SSE"):
        run(test())


def test_http_error_is_explicit_and_does_not_echo_response_body():
    async def test():
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda request: httpx.Response(401, text="secret-ish body"))) as client:
            return await chat_completions_stream(base_url="https://example.test", model="m", messages=[], api_key="hidden", http_client=client)
    with pytest.raises(LLMClientError, match="HTTP 401") as error:
        run(test())
    assert "secret-ish" not in str(error.value) and "hidden" not in str(error.value)


def test_invalid_tool_json_fails_explicitly():
    body = sse({"choices": [{"delta": {"tool_calls": [{"index": 0, "id": "x", "function": {"name": "read_file", "arguments": "{bad"}}]}}]}, "[DONE]")
    async def test():
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda request: httpx.Response(200, content=body))) as client:
            return await chat_completions_stream(base_url="https://example.test", model="m", messages=[], http_client=client)
    with pytest.raises(LLMClientError, match="invalid JSON arguments"):
        run(test())


def test_connection_failure_is_explicit():
    def handler(request):
        raise httpx.ConnectError("offline", request=request)
    async def test():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await chat_completions_stream(base_url="https://example.test", model="m", messages=[], http_client=client)
    with pytest.raises(LLMClientError, match="connection failed"):
        run(test())


def test_tools_payload_and_truncated_stream_rejection():
    seen = {}
    sample_tools = [{"type": "function", "function": {"name": "list_files", "parameters": {"type": "object", "properties": {}}}}]
    complete_body = sse({"choices": [{"delta": {"content": "ok"}}]}, "[DONE]")

    def ok_handler(request):
        seen["payload"] = json.loads(request.content)
        return httpx.Response(200, content=complete_body)

    async def test_ok():
        async with httpx.AsyncClient(transport=httpx.MockTransport(ok_handler)) as client:
            return await chat_completions_stream(base_url="https://example.test", model="m", messages=[], tools=sample_tools, http_client=client)

    res = run(test_ok())
    assert res.content == "ok"
    assert seen["payload"]["tools"] == sample_tools
    assert seen["payload"]["tool_choice"] == "auto"

    truncated_body = sse({"choices": [{"delta": {"content": "partial"}}]})

    async def test_truncated():
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda req: httpx.Response(200, content=truncated_body))) as client:
            return await chat_completions_stream(base_url="https://example.test", model="m", messages=[], http_client=client)

    with pytest.raises(LLMClientError, match=r"\[DONE\]"):
        run(test_truncated())