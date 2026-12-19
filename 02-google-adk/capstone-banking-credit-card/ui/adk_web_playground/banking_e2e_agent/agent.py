"""ADK Web Playground entry point (`python -m google.adk.cli web --port 8001`).

Seeds a clean default synthetic LeadProfile + CreditApplication when a fresh
`adk web` chat starts with empty session.state, while preserving any custom
values edited in ADK Web's State panel.
"""

import sys
from pathlib import Path
from typing import AsyncGenerator

CAPSTONE_ROOT = Path(__file__).resolve().parents[3]
if str(CAPSTONE_ROOT) not in sys.path:
    sys.path.insert(0, str(CAPSTONE_ROOT))

from google.adk.agents import BaseAgent, SequentialAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions
from google.genai import types

from shared.model_provider import get_adk_model
from shared.schemas import CreditApplication, LeadProfile
from e2e_orchestrator.agents import build_e2e_banking_pipeline


class SeedPlaygroundStateAgent(BaseAgent):
    """Populate default synthetic demo state only if not already present in session.state."""

    async def _run_async_impl(self, context: InvocationContext) -> AsyncGenerator[Event, None]:
        delta = {}
        if "lead_profile" not in context.session.state:
            delta["lead_profile"] = LeadProfile(
                lead_id="ADK-WEB-01",
                city="Bengaluru",
                monthly_income_inr=120000,
                primary_spend_category="travel",
                marketing_consent=True,
                dnd_registered=False,
            ).model_dump()

        if "application" not in context.session.state:
            delta["application"] = CreditApplication(
                application_id="APP-ADK-WEB-01",
                applicant_name="Neha Sharma",
                pan_synthetic="ABCDE1234F",
                age=29,
                employment_type="salaried",
                monthly_income_inr=120000,
                existing_monthly_emi_inr=15000,
                requested_card_id="CARD_MILES_PLATINUM",
                requested_limit_inr=250000,
                kyc_verified=True,
                cibil_score=785,
                ip_country_mismatch=False,
            ).model_dump()

        if delta:
            yield Event(
                author=self.name,
                content=types.Content(role="assistant", parts=[types.Part(text="Seeded default synthetic demo state.")]),
                actions=EventActions(state_delta=delta),
            )


root_agent = SequentialAgent(
    name="BankingAdkWebPlayground",
    sub_agents=[
        SeedPlaygroundStateAgent(name="seed_playground_state"),
        build_e2e_banking_pipeline(get_adk_model()),
    ],
)
