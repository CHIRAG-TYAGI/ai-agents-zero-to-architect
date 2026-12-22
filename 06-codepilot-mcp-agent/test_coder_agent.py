from types import SimpleNamespace

import coder_agent


class FakeConsole:
    def __init__(self, answer):
        self.answer = answer
        self.printed = []
    def print(self, *args, **kwargs):
        self.printed.append((args, kwargs))
    def input(self, _prompt):
        return self.answer


def test_approval_refusal_returns_exact_tool_result(monkeypatch):
    fake = FakeConsole("n")
    monkeypatch.setattr(coder_agent, "console", fake)
    approved = coder_agent.ask_approval("run_command", {"command": "pytest -q"}, prompt=fake)
    assert approved is False
    assert coder_agent.declined_tool_result() == "User declined this action"
    assert any(getattr(item, "code", "") == "pytest -q" for args, _ in fake.printed for item in args)


def test_only_explicit_yes_approves(monkeypatch):
    fake = FakeConsole("yes")
    monkeypatch.setattr(coder_agent, "console", fake)
    assert coder_agent.ask_approval("write_new_file", {"path": "new.txt", "content": "sample"}, prompt=fake) is True


def test_tool_schema_compatibility_accepts_both_field_names():
    converted = coder_agent.mcp_tools_to_openai([
        SimpleNamespace(name="new_shape", description="new", input_schema={"type": "object", "properties": {"x": {"type": "string"}}}),
        SimpleNamespace(name="old_shape", description="old", inputSchema={"type": "object", "properties": {}}),
    ])
    assert converted[0]["function"]["parameters"]["properties"]["x"]["type"] == "string"
    assert converted[1]["function"]["name"] == "old_shape"

def test_declining_run_command_prevents_tool_call(monkeypatch):
    import asyncio
    from llm_client import ToolCall

    fake_console = FakeConsole("n")
    monkeypatch.setattr(coder_agent, "console", fake_console)

    class FakeClient:
        def __init__(self):
            self.calls = []
        async def call_tool(self, name, arguments):
            self.calls.append((name, arguments))
            return SimpleNamespace(content=[SimpleNamespace(text="executed")], structured_content=None, is_error=False)

    client = FakeClient()
    output = asyncio.run(coder_agent._call_tool(client, ToolCall("id", "run_command", {"command": "pytest -q"})))
    assert output == "User declined this action"
    assert client.calls == []
    assert any(getattr(item, "code", "") == "pytest -q" for args, _ in fake_console.printed for item in args)


def test_edit_diff_is_shown_before_approval_and_decline_blocks_mutation(monkeypatch):
    import asyncio
    from llm_client import ToolCall

    fake_console = FakeConsole("n")
    monkeypatch.setattr(coder_agent, "console", fake_console)

    class FakeClient:
        def __init__(self):
            self.calls = []
        async def call_tool(self, name, arguments):
            self.calls.append((name, arguments))
            if name == "preview_edit":
                return SimpleNamespace(content=[SimpleNamespace(text="--- a/a.py\n+++ b/a.py\n-old\n+new\n")], structured_content=None, is_error=False)
            return SimpleNamespace(content=[SimpleNamespace(text="unexpected mutation")], structured_content=None, is_error=False)

    client = FakeClient()
    output = asyncio.run(coder_agent._call_tool(client, ToolCall("id", "apply_edit", {"path": "a.py", "old_text": "old", "new_text": "new"})))
    assert output == "User declined this action"
    assert [name for name, _ in client.calls] == ["preview_edit"]
    assert any(getattr(item, "code", "").startswith("--- a/a.py") for args, _ in fake_console.printed for item in args)


def test_explicit_yes_allows_one_approved_tool_call(monkeypatch):
    import asyncio
    from llm_client import ToolCall

    fake_console = FakeConsole("y")
    monkeypatch.setattr(coder_agent, "console", fake_console)

    class FakeClient:
        def __init__(self):
            self.calls = []
        async def call_tool(self, name, arguments):
            self.calls.append((name, arguments))
            return SimpleNamespace(content=[SimpleNamespace(text="Exit code: 0")], structured_content=None, is_error=False)

    client = FakeClient()
    output = asyncio.run(coder_agent._call_tool(client, ToolCall("id", "run_command", {"command": "pytest -q"})))
    assert output == "Exit code: 0"
    assert len(client.calls) == 1 and client.calls[0][0] == "run_command"


def test_run_agent_passes_mcp_tools_to_llm_over_stdio(tmp_path, monkeypatch):
    import asyncio
    from llm_client import ChatCompletionResult, ToolCall

    (tmp_path / "hello.py").write_text("x = 1\n", encoding="utf-8")
    monkeypatch.setattr(coder_agent, "console", FakeConsole("n"))
    calls = []

    async def fake_stream(*, base_url, model, messages, api_key=None, tools=None, tool_choice="auto", temperature=0.1):
        calls.append({"tools": tools, "messages": list(messages)})
        if len(calls) == 1:
            return ChatCompletionResult(tool_calls=[ToolCall("c1", "list_files", {"subdir": ".", "max_depth": 1})], usage={"total_tokens": 10}, latency_ms=5)
        return ChatCompletionResult(content="Found hello.py", usage={"total_tokens": 12}, latency_ms=5)

    monkeypatch.setattr(coder_agent, "chat_completions_stream", fake_stream)
    rc = asyncio.run(coder_agent.run_agent(tmp_path, "list workspace", "https://example.test", "k", "qwen3:8b"))
    assert rc == 0
    assert len(calls) == 2
    tool_names = [t["function"]["name"] for t in (calls[0]["tools"] or [])]
    assert {"list_files", "read_file", "apply_edit", "run_command"}.issubset(set(tool_names))
    assert any(m.get("role") == "tool" and "hello.py" in m.get("content", "") for m in calls[1]["messages"])