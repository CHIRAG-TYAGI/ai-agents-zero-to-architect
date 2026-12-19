"""End-to-End Banking Capstone Runner (3 Synthetic Scenarios)."""

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from shared.model_provider import get_adk_model
from shared.schemas import CreditApplication, LeadProfile
from e2e_orchestrator.agents import build_e2e_banking_pipeline


async def run_e2e_case(label: str, lead: LeadProfile, app: CreditApplication):
    app_name, user_id, session_id = "banking_e2e_app", app.application_id, f"e2e_{app.application_id}"
    session_service = InMemorySessionService()
    await session_service.create_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id,
        state={"lead_profile": lead.model_dump(), "application": app.model_dump()},
    )

    pipeline = build_e2e_banking_pipeline(get_adk_model())
    runner = Runner(agent=pipeline, app_name=app_name, session_service=session_service)

    async for _ in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=types.Content(role="user", parts=[types.Part(text="Process credit card lead through issuance.")]),
    ):
        pass

    s = (await session_service.get_session(app_name=app_name, user_id=user_id, session_id=session_id)).state
    print(f"\n================ {label} ================")
    print("Marketing Status:", s.get("marketing_status"))
    print("Underwriting:", s.get("final_decision"), "| Limit INR:", f"{s.get('approved_limit_inr', 0):,}")
    print("Customer Message:\n", s.get("customer_communication"))
    print("Audit Record:", json.dumps(s.get("audit_record", {}), indent=2))


async def main():
    # Case 1: Clean prime applicant (auto-approved within INR 3L policy)
    await run_e2e_case(
        "CASE 1: PRIME AUTO-APPROVE",
        LeadProfile(lead_id="L-1", city="Pune", monthly_income_inr=85000, primary_spend_category="groceries_upi"),
        CreditApplication(
            application_id="APP-E2E-01",
            applicant_name="Neha Sharma",
            pan_synthetic="ABCDE1234F",
            age=28,
            employment_type="salaried",
            monthly_income_inr=85000,
            existing_monthly_emi_inr=10000,
            requested_card_id="CARD_RUPAY_CASHBACK",
            requested_limit_inr=200000,
            kyc_verified=True,
            cibil_score=780,
        ),
    )

    # Case 2: Low CIBIL declined -> Next-Best-Offer (Secured FD Card)
    await run_e2e_case(
        "CASE 2: LOW CIBIL -> SECURED FD NBO",
        LeadProfile(lead_id="L-2", city="Jaipur", monthly_income_inr=45000, primary_spend_category="first_time_credit"),
        CreditApplication(
            application_id="APP-E2E-02",
            applicant_name="Vikram Patel",
            pan_synthetic="FGHIJ5678K",
            age=24,
            employment_type="salaried",
            monthly_income_inr=45000,
            existing_monthly_emi_inr=5000,
            requested_card_id="CARD_RUPAY_CASHBACK",
            requested_limit_inr=100000,
            kyc_verified=True,
            cibil_score=610,
        ),
    )


if __name__ == "__main__":
    asyncio.run(main())
