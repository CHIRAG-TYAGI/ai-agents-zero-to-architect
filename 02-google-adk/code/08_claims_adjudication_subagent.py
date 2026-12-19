"""Business Recipe 4 (Google ADK): Healthcare / Insurance Claims Adjudication.

Agents (4 across Parent + Nested Sub-Pipeline):
  1. intake_agent         (BaseAgent) -> Normalizes claim metadata
  2. medical_audit_team   (Nested SequentialAgent):
       a. policy_auditor_agent (BaseAgent) -> Computes plan cap & eligible amount in temp:coverage_notes
       b. medical_coder_agent  (LlmAgent)  -> Summarizes mock code-pair + coverage -> state['audit_summary']
  3. payout_approver_agent (LlmAgent) -> Produces final adjudication decision from {audit_summary}
"""

import asyncio
from typing import AsyncGenerator

from google.adk.agents import BaseAgent, LlmAgent, SequentialAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from model_provider import get_adk_model


class IntakeAgent(BaseAgent):
    async def _run_async_impl(self, context: InvocationContext) -> AsyncGenerator[Event, None]:
        tier = str(context.session.state.get("plan_tier", "Standard")).strip()
        yield Event(
            author=self.name,
            content=types.Content(role="assistant", parts=[types.Part(text=f"Normalized plan tier: {tier}")]),
            actions=EventActions(state_delta={"plan_tier": tier}),
        )


class PolicyAuditorAgent(BaseAgent):
    async def _run_async_impl(self, context: InvocationContext) -> AsyncGenerator[Event, None]:
        s = context.session.state
        tier = s.get("plan_tier", "Standard")
        billed = float(s.get("billed_amount", 0.0))
        max_cap = 5000.0 if tier.lower() == "gold" else 1500.0
        eligible = min(billed, max_cap)
        note = f"Mock code-pair check: PASS. Plan '{tier}' cap=${max_cap:.0f}; eligible amount=${eligible:.2f}."
        # temp: prefix keeps internal audit scratchpad scoped to this single invocation
        yield Event(
            author=self.name,
            content=types.Content(role="assistant", parts=[types.Part(text=note)]),
            actions=EventActions(state_delta={"temp:coverage_notes": note}),
        )


async def main():
    model = get_adk_model()

    medical_coder_agent = LlmAgent(
        name="medical_coder_agent",
        model=model,
        instruction=(
            "Summarize this claim audit note cleanly in 1-2 sentences without inventing new numbers:\n"
            "{temp:coverage_notes}"
        ),
        output_key="audit_summary",
    )

    medical_audit_team = SequentialAgent(
        name="medical_audit_team",
        sub_agents=[PolicyAuditorAgent(name="policy_auditor_agent"), medical_coder_agent],
    )

    payout_approver_agent = LlmAgent(
        name="payout_approver_agent",
        model=model,
        instruction=(
            "You are a claims payout approver. Give a concise 2-sentence adjudication decision for claim {claim_id}:\n"
            "{audit_summary}"
        ),
        output_key="payout_decision",
    )

    pipeline = SequentialAgent(
        name="ClaimsAdjudicationPipeline",
        sub_agents=[IntakeAgent(name="intake_agent"), medical_audit_team, payout_approver_agent],
    )

    app_name, user_id, session_id = "adk_claims_demo", "adjuster_1", "clm_8842"
    session_service = InMemorySessionService()
    await session_service.create_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id,
        state={"claim_id": "CLM-8842", "plan_tier": "Gold", "billed_amount": 950.0},
    )
    runner = Runner(agent=pipeline, app_name=app_name, session_service=session_service)

    async for _ in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=types.Content(
            role="user",
            parts=[types.Part(text="Claim CLM-8842: Diagnosis M54.5, Procedure 97110, Billed $950.00.")],
        ),
    ):
        pass

    s = (await session_service.get_session(app_name=app_name, user_id=user_id, session_id=session_id)).state
    print("\n--- Audit Team Summary ---\n", s.get("audit_summary", ""))
    print("\n--- Final Payout Decision ---\n", s.get("payout_decision", ""))


if __name__ == "__main__":
    asyncio.run(main())
