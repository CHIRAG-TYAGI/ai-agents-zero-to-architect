"""Lesson 1: Pure ADK LoopAgent + BaseAgent (NO LLM or API key required!).

Demonstrates:
  - Custom BaseAgent overriding _run_async_impl(self, context: InvocationContext)
  - LoopAgent repeating sub_agents up to max_iterations
  - EventActions(escalate=True) breaking the loop early once quality >= 8
  - Runner + InMemorySessionService
"""

import asyncio
from typing import AsyncGenerator

from google.adk.agents import BaseAgent, LoopAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types


class WriterAgent(BaseAgent):
    async def _run_async_impl(self, context: InvocationContext) -> AsyncGenerator[Event, None]:
        state = context.session.state
        version = state.get("draft_version", 0) + 1
        topic = state.get("topic", "Why Google ADK separates Workflow and LLM agents")
        history = list(state.get("history", []))
        history.append(f"Writer produced draft v{version} on '{topic}'")

        yield Event(
            author=self.name,
            content=types.Content(role="assistant", parts=[types.Part(text=f"Produced draft v{version}")]),
            actions=EventActions(state_delta={"draft_version": version, "history": history}),
        )


class ReviewerAgent(BaseAgent):
    async def _run_async_impl(self, context: InvocationContext) -> AsyncGenerator[Event, None]:
        state = context.session.state
        score = min(10, state.get("quality_score", 2) + 4)
        version = state.get("draft_version", 0)
        history = list(state.get("history", []))
        history.append(f"Reviewer scored draft v{version} -> {score}/10")

        approved = score >= 8
        yield Event(
            author=self.name,
            content=types.Content(role="assistant", parts=[types.Part(text=f"Score {score}/10 (approved={approved})")]),
            actions=EventActions(
                escalate=approved,
                state_delta={"quality_score": score, "history": history},
            ),
        )


async def main():
    app_name, user_id, session_id = "adk_lesson_1", "learner", "session_1"
    session_service = InMemorySessionService()
    await session_service.create_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id,
        state={
            "topic": "Why Google ADK separates Workflow and LLM agents",
            "draft_version": 0,
            "quality_score": 2,
            "history": ["Started ADK workflow"],
        },
    )

    loop_agent = LoopAgent(
        name="DraftRefinementLoop",
        max_iterations=3,
        sub_agents=[WriterAgent(name="WriterAgent"), ReviewerAgent(name="ReviewerAgent")],
    )
    runner = Runner(agent=loop_agent, app_name=app_name, session_service=session_service)

    async for event in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=types.Content(role="user", parts=[types.Part(text="Run draft review loop.")]),
    ):
        if event.content and event.content.parts:
            print(f"[{event.author}] {event.content.parts[0].text}")

    session = await session_service.get_session(app_name=app_name, user_id=user_id, session_id=session_id)
    print("\n--- Final Session State ---")
    print(f"Version: v{session.state['draft_version']} (Score: {session.state['quality_score']}/10)")
    for item in session.state["history"]:
        print(f"  - {item}")


if __name__ == "__main__":
    asyncio.run(main())
