"""Lesson 4: Sequential Coordinator Pipeline (output_key + State Templating).

Demonstrates:
  - SequentialAgent orchestrating researcher_agent -> writer_agent deterministically
  - output_key saving researcher output directly into session.state['research_notes']
  - {research_notes} prompt templating inside writer_agent
"""

import asyncio

from google.adk.agents import LlmAgent, SequentialAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from model_provider import get_adk_model


async def main():
    model = get_adk_model()

    researcher_agent = LlmAgent(
        name="researcher_agent",
        model=model,
        instruction="You are a concise AI Architect researcher. List 3 crisp technical bullet points for the user's topic.",
        output_key="research_notes",
    )

    writer_agent = LlmAgent(
        name="writer_agent",
        model=model,
        instruction=(
            "You are a technical writer. Turn these research notes into one clear beginner-friendly paragraph:\n\n"
            "{research_notes}"
        ),
        output_key="final_draft",
    )

    pipeline = SequentialAgent(
        name="ResearchWriterPipeline",
        sub_agents=[researcher_agent, writer_agent],
    )

    app_name, user_id, session_id = "adk_lesson_4", "learner", "seq_1"
    session_service = InMemorySessionService()
    await session_service.create_session(app_name=app_name, user_id=user_id, session_id=session_id)

    runner = Runner(agent=pipeline, app_name=app_name, session_service=session_service)

    async for _ in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=types.Content(
            role="user",
            parts=[types.Part(text="When should a team choose LangGraph vs Google ADK?")],
        ),
    ):
        pass

    session = await session_service.get_session(app_name=app_name, user_id=user_id, session_id=session_id)
    print("\n--- Research Notes ---\n", session.state.get("research_notes", ""))
    print("\n--- Final Draft ---\n", session.state.get("final_draft", ""))


if __name__ == "__main__":
    asyncio.run(main())
