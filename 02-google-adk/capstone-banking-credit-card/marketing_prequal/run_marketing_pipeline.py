"""Standalone runner for Segregated Module 1: Marketing & Pre-Qualification."""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from shared.model_provider import get_adk_model
from shared.schemas import LeadProfile
from marketing_prequal.agents import build_marketing_pipeline


async def run_scenario(lead: LeadProfile):
    app_name, user_id, session_id = "banking_mkt_app", lead.lead_id, f"mkt_{lead.lead_id}"
    session_service = InMemorySessionService()
    await session_service.create_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id,
        state={"lead_profile": lead.model_dump()},
    )

    pipeline = build_marketing_pipeline(get_adk_model())
    runner = Runner(agent=pipeline, app_name=app_name, session_service=session_service)

    async for _ in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=types.Content(role="user", parts=[types.Part(text="Generate compliant pre-qual offer.")]),
    ):
        pass

    s = (await session_service.get_session(app_name=app_name, user_id=user_id, session_id=session_id)).state
    print(f"\n=== Marketing Result for {lead.lead_id} (DND={lead.dnd_registered}) ===")
    print("Status:", s.get("marketing_status"))
    print("Feedback:", s.get("marketing_feedback"))
    print("Segment:", s.get("marketing_segment", "N/A"))
    print("Pitch:\n", s.get("marketing_pitch", "(Blocked)"))


async def main():
    await run_scenario(
        LeadProfile(
            lead_id="LEAD-001",
            city="Bengaluru",
            monthly_income_inr=120000,
            primary_spend_category="travel",
            marketing_consent=True,
            dnd_registered=False,
        )
    )
    await run_scenario(
        LeadProfile(
            lead_id="LEAD-002-DND",
            city="Mumbai",
            monthly_income_inr=90000,
            primary_spend_category="groceries_upi",
            marketing_consent=True,
            dnd_registered=True,
        )
    )


if __name__ == "__main__":
    asyncio.run(main())
