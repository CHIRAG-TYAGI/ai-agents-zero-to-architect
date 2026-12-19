"""Lesson 3: Human-in-the-Loop (HITL) Approval Gate in Google ADK.

Demonstrates:
  - ToolContext inspecting session.state['approved'] before executing sensitive actions
  - Two-phase pause & resume via InMemorySessionService state updates
  - Note: Requires a tool-capable model (Gemini or Ollama `qwen2.5:7b` / `llama3.2`)
"""

import asyncio

from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools import ToolContext
from google.genai import types

from model_provider import get_adk_model


def send_production_alert(channel: str, message: str, tool_context: ToolContext) -> dict:
    """Send an alert to a production channel. Pauses until human approves in session state."""
    if tool_context.state.get("approved") is None:
        tool_context.state["pending_alert"] = {"channel": channel, "message": message}
        tool_context.actions.escalate = True
        return {
            "status": "PAUSED_FOR_APPROVAL",
            "question": f"Approve sending alert to #{channel}: '{message}'?",
        }

    if tool_context.state.get("approved") is True:
        return {"status": "SENT", "detail": f"SIMULATED: Sent alert to #{channel}: {message}"}

    return {"status": "CANCELLED", "detail": "Human rejected sending the production alert."}


async def run_phase(runner: Runner, user_id: str, session_id: str, prompt: str):
    async for event in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=types.Content(role="user", parts=[types.Part(text=prompt)]),
    ):
        if event.is_final_response() and event.content and event.content.parts:
            print(f"[{event.author}] {event.content.parts[0].text}")


async def main():
    app_name, user_id, session_id = "adk_hitl_demo", "ops_user", "hitl_1"
    session_service = InMemorySessionService()
    await session_service.create_session(app_name=app_name, user_id=user_id, session_id=session_id)

    agent = LlmAgent(
        name="OpsAlertAgent",
        model=get_adk_model(),
        instruction="Call send_production_alert when asked to send an ops alert. Report its exact status.",
        tools=[send_production_alert],
    )
    runner = Runner(agent=agent, app_name=app_name, session_service=session_service)

    print("--- 1. Initial Run (Will pause for approval) ---")
    await run_phase(runner, user_id, session_id, "Send a production alert to ops-oncall saying 'Database latency spiked'.")

    session = await session_service.get_session(app_name=app_name, user_id=user_id, session_id=session_id)
    pending = session.state.get("pending_alert")
    if pending:
        print("\n[PAUSED FOR HITL]:", pending)
        approved = input("Approve this action? (y/n): ").strip().lower() == "y"
        session.state["approved"] = approved

        print("\n--- 2. Resuming After Human Decision ---")
        await run_phase(runner, user_id, session_id, "Resume and finalize the pending production alert request.")


if __name__ == "__main__":
    asyncio.run(main())
