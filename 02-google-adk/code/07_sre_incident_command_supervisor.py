"""Business Recipe 3 (Google ADK): SaaS DevOps / SRE Incident Response Copilot.

Agents:
  1. log_investigator_agent -> Analyzes raw alert/logs -> state['root_cause']
  2. runbook_agent          -> Reads {root_cause} -> state['mitigation_plan']
  3. comms_agent            -> Reads {root_cause} & {mitigation_plan} -> state['status_update']

Pattern: Deterministic SequentialAgent replacing LLM supervisor overhead.
"""

import asyncio

from google.adk.agents import LlmAgent, SequentialAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from model_provider import get_adk_model


async def main():
    model = get_adk_model()

    log_investigator_agent = LlmAgent(
        name="log_investigator_agent",
        model=model,
        instruction="You are an SRE log analyst. Identify the root cause from the incident alert and logs in 2 concise sentences.",
        output_key="root_cause",
    )

    runbook_agent = LlmAgent(
        name="runbook_agent",
        model=model,
        instruction="You are a DevOps runbook specialist. Provide 3 numbered safe mitigation steps for:\n\n{root_cause}",
        output_key="mitigation_plan",
    )

    comms_agent = LlmAgent(
        name="comms_agent",
        model=model,
        instruction=(
            "Draft a crisp 2-sentence customer status-page update (no internal secrets).\n"
            "Root cause: {root_cause}\nMitigation: {mitigation_plan}"
        ),
        output_key="status_update",
    )

    pipeline = SequentialAgent(
        name="SreIncidentPipeline",
        sub_agents=[log_investigator_agent, runbook_agent, comms_agent],
    )

    app_name, user_id, session_id = "adk_sre_demo", "sre_oncall", "inc_502"
    session_service = InMemorySessionService()
    await session_service.create_session(app_name=app_name, user_id=user_id, session_id=session_id)
    runner = Runner(agent=pipeline, app_name=app_name, session_service=session_service)

    incident_prompt = (
        "Alert: 502 Bad Gateway spike on checkout-api (us-east-1)\n"
        "Logs:\n"
        "ERROR pool_exhausted: max_connections=100 reached on primary-db\n"
        "WARN deploy-v2.14.0 started 4m ago (added unindexed query on orders.customer_email)"
    )

    async for _ in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=types.Content(role="user", parts=[types.Part(text=incident_prompt)]),
    ):
        pass

    s = (await session_service.get_session(app_name=app_name, user_id=user_id, session_id=session_id)).state
    print("\n--- Root Cause ---\n", s.get("root_cause", ""))
    print("\n--- Mitigation Runbook ---\n", s.get("mitigation_plan", ""))
    print("\n--- Status Update ---\n", s.get("status_update", ""))


if __name__ == "__main__":
    asyncio.run(main())
