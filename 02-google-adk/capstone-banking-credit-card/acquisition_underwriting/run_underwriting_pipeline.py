"""Standalone runner for Segregated Module 2: Acquisition & Underwriting."""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from shared.model_provider import get_adk_model
from shared.schemas import CreditApplication
from acquisition_underwriting.agents import build_underwriting_pipeline


async def run_application(app: CreditApplication, auto_hitl_approve: bool | None = None):
    app_name, user_id, session_id = "banking_uw_app", app.application_id, f"uw_{app.application_id}"
    session_service = InMemorySessionService()
    await session_service.create_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id,
        state={"application": app.model_dump()},
    )
    pipeline = build_underwriting_pipeline(get_adk_model())
    runner = Runner(agent=pipeline, app_name=app_name, session_service=session_service)

    async for _ in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=types.Content(role="user", parts=[types.Part(text="Run full underwriting checks.")]),
    ):
        pass

    s = (await session_service.get_session(app_name=app_name, user_id=user_id, session_id=session_id)).state
    if s.get("hitl_pending"):
        print(f"\n[HITL PAUSED for {app.application_id}]: {s.get('guardrail_reason')}")
        if auto_hitl_approve is None:
            decision = input("Credit Officer - approve limit? (y/n): ").strip().lower() == "y"
        else:
            decision = auto_hitl_approve
        session = await session_service.get_session(app_name=app_name, user_id=user_id, session_id=session_id)
        session.state["officer_approved"] = decision
        async for _ in runner.run_async(
            user_id=user_id,
            session_id=session_id,
            new_message=types.Content(role="user", parts=[types.Part(text="Finalize HITL underwriting decision.")]),
        ):
            pass
        s = (await session_service.get_session(app_name=app_name, user_id=user_id, session_id=session_id)).state

    print(f"\n=== Underwriting Result for {app.application_id} ===")
    print("Masked PAN:", s.get("masked_pan"))
    print("Reports:", s.get("kyc_report"), "|", s.get("bureau_report"), "|", s.get("fraud_report"))
    print("Underwriter Memo:", s.get("underwriter_memo"))
    print("Final Decision:", s.get("final_decision"), "| Approved Limit: INR", f"{s.get('approved_limit_inr', 0):,}")
    print("Policy Reason:", s.get("guardrail_reason"))


async def main():
    # High-limit HNI application triggering Senior Credit Officer HITL (> INR 3,00,000)
    await run_application(
        CreditApplication(
            application_id="APP-101-HNI",
            applicant_name="Rohan Verma",
            pan_synthetic="ABCDE1234F",
            age=32,
            employment_type="salaried",
            monthly_income_inr=160000,
            existing_monthly_emi_inr=20000,
            requested_card_id="CARD_MILES_PLATINUM",
            requested_limit_inr=450000,
            kyc_verified=True,
            cibil_score=790,
            ip_country_mismatch=False,
        )
    )


if __name__ == "__main__":
    asyncio.run(main())
