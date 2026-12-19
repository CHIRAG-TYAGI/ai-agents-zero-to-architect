"""Lesson 2: Tool-Calling ADK LlmAgent with Multi-Turn Session Memory.

Demonstrates:
  - Python functions directly passed in LlmAgent(tools=[...])
  - InMemorySessionService preserving conversation turns across calls
  - Note: Requires a tool-capable model (Gemini or Ollama `qwen2.5:7b` / `llama3.2`)
"""

import asyncio

from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from model_provider import get_adk_model


def multiply(a: float, b: float) -> float:
    """Multiply two numbers together."""
    return a * b


def lookup_framework_tip(framework: str) -> str:
    """Look up a quick architectural tip for a given agentic framework."""
    tips = {
        "langgraph": "Use LangGraph for cyclic state machines, checkpointing, and HITL.",
        "adk": "Use Google ADK for Workflow/LLM agent separation, MCP, and A2A.",
        "strands": "Use AWS Strands + Bedrock AgentCore for isolated microVM execution.",
    }
    return tips.get(framework.lower(), f"No stored tip for {framework}.")


async def ask_turn(runner: Runner, user_id: str, session_id: str, prompt: str):
    async for event in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=types.Content(role="user", parts=[types.Part(text=prompt)]),
    ):
        if event.is_final_response() and event.content and event.content.parts:
            print(event.content.parts[0].text)


async def main():
    app_name, user_id, session_id = "adk_lesson_2", "learner", "study_session_1"
    session_service = InMemorySessionService()
    await session_service.create_session(app_name=app_name, user_id=user_id, session_id=session_id)

    agent = LlmAgent(
        name="StudyAssistant",
        model=get_adk_model(),
        instruction="You are a concise AI Architect assistant. Use tools for math or framework tips.",
        tools=[multiply, lookup_framework_tip],
    )
    runner = Runner(agent=agent, app_name=app_name, session_service=session_service)

    print("--- Turn 1 ---")
    await ask_turn(runner, user_id, session_id, "Multiply 12 by 7, and give me a tip on adk.")

    print("\n--- Turn 2 (Remembers Turn 1 via SessionService) ---")
    await ask_turn(runner, user_id, session_id, "What number did we just calculate, and which framework was the tip for?")


if __name__ == "__main__":
    asyncio.run(main())
