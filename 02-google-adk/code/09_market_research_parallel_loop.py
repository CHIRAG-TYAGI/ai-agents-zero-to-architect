"""Business Recipe 5 (Google ADK): B2B Market Research (ParallelAgent + LoopAgent).

Agents:
  1. ParallelAgent: 3 competitor analysts (LangGraph, Google ADK, AWS Strands) running concurrently
  2. LoopAgent (max_iterations=2):
       a. strategy_writer_agent -> Synthesizes parallel findings
       b. critic_agent          -> Evaluates brief (APPROVE / REVISE)
       c. loop_exit_checker     -> BaseAgent emitting EventActions(escalate=True) on APPROVE
"""

import asyncio
from typing import AsyncGenerator

from google.adk.agents import BaseAgent, LlmAgent, LoopAgent, ParallelAgent, SequentialAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from model_provider import get_adk_model


class LoopExitChecker(BaseAgent):
    async def _run_async_impl(self, context: InvocationContext) -> AsyncGenerator[Event, None]:
        feedback = context.session.state.get("critic_feedback", "")
        rev = context.session.state.get("revision_count", 0) + 1
        approved = feedback.strip().upper().startswith("APPROVE")
        yield Event(
            author=self.name,
            content=types.Content(role="assistant", parts=[types.Part(text=f"Revision {rev}: approved={approved}")]),
            actions=EventActions(escalate=approved, state_delta={"revision_count": rev}),
        )


def make_analyst(name: str, target: str, output_key: str, model) -> LlmAgent:
    return LlmAgent(
        name=name,
        model=model,
        instruction=(
            f"You are a B2B AI Architect analyst evaluating **{target}** for an enterprise FinTech startup. "
            "Summarize 1 strength and 1 trade-off in 2 concise sentences."
        ),
        output_key=output_key,
    )


async def main():
    model = get_adk_model()

    parallel_analysts = ParallelAgent(
        name="ParallelCompetitorAnalysts",
        sub_agents=[
            make_analyst("analyst_langgraph", "LangGraph", "finding_langgraph", model),
            make_analyst("analyst_google_adk", "Google ADK", "finding_adk", model),
            make_analyst("analyst_aws_strands", "AWS Strands + AgentCore", "finding_strands", model),
        ],
    )

    strategy_writer = LlmAgent(
        name="strategy_writer_agent",
        model=model,
        instruction=(
            "Write a concise 1-paragraph executive strategy recommendation using these 3 analyses "
            "(and address any critic feedback if present):\n\n"
            "LangGraph: {finding_langgraph}\n"
            "Google ADK: {finding_adk}\n"
            "AWS Strands: {finding_strands}\n"
            "Previous critic feedback: {critic_feedback}"
        ),
        output_key="strategy_brief",
    )

    critic_agent = LlmAgent(
        name="critic_agent",
        model=model,
        instruction=(
            "Check if this strategy brief gives a clear recommendation and trade-off. "
            "Reply starting with APPROVE or REVISE followed by 1 sentence:\n\n{strategy_brief}"
        ),
        output_key="critic_feedback",
    )

    refinement_loop = LoopAgent(
        name="StrategyRefinementLoop",
        max_iterations=2,
        sub_agents=[strategy_writer, critic_agent, LoopExitChecker(name="loop_exit_checker")],
    )

    pipeline = SequentialAgent(
        name="MarketResearchPipeline",
        sub_agents=[parallel_analysts, refinement_loop],
    )

    app_name, user_id, session_id = "adk_research_demo", "strategist_1", "res_1"
    session_service = InMemorySessionService()
    await session_service.create_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id,
        state={"critic_feedback": "None yet.", "revision_count": 0},
    )
    runner = Runner(agent=pipeline, app_name=app_name, session_service=session_service)

    async for _ in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=types.Content(
            role="user",
            parts=[types.Part(text="Which agentic orchestration stack should an enterprise FinTech startup adopt?")],
        ),
    ):
        pass

    s = (await session_service.get_session(app_name=app_name, user_id=user_id, session_id=session_id)).state
    print("\n--- Parallel Findings ---")
    print("LangGraph:", s.get("finding_langgraph", ""))
    print("Google ADK:", s.get("finding_adk", ""))
    print("AWS Strands:", s.get("finding_strands", ""))
    print(f"\n--- Strategy Brief (Revisions: {s.get('revision_count')}) ---\n", s.get("strategy_brief", ""))
    print("\n--- Critic Feedback ---\n", s.get("critic_feedback", ""))


if __name__ == "__main__":
    asyncio.run(main())
