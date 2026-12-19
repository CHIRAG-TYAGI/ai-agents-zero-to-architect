"""Business Recipe 2 (Google ADK): FinTech Loan & Fraud Underwriting.

Agents (5 total):
  1. kyc_agent                   (BaseAgent) -> Identity check -> session.state['kyc_report']
  2. credit_risk_agent           (LlmAgent)  -> Credit/DTI analysis -> session.state['credit_report']
  3. fraud_check_agent           (BaseAgent) -> Anomaly signal -> session.state['fraud_report']
     (1-3 run concurrently inside ParallelAgent)
  4. underwriter_decision_agent  (LlmAgent)  -> Synthesizes all 3 reports
  5. compliance_guardrail_agent  (BaseAgent) -> Deterministic policy gate blocking APPROVE on HIGH RISK
"""

import asyncio
from typing import AsyncGenerator

from google.adk.agents import BaseAgent, LlmAgent, ParallelAgent, SequentialAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from model_provider import get_adk_model


class KycAgent(BaseAgent):
    async def _run_async_impl(self, context: InvocationContext) -> AsyncGenerator[Event, None]:
        s = context.session.state
        status = "PASS" if s.get("kyc_verified") else "FAIL (missing ID verification)"
        report = f"[KYC Agent] {s.get('applicant_id', 'Applicant-001')}: {status}"
        yield Event(
            author=self.name,
            content=types.Content(role="assistant", parts=[types.Part(text=report)]),
            actions=EventActions(state_delta={"kyc_report": report}),
        )


class FraudCheckAgent(BaseAgent):
    async def _run_async_impl(self, context: InvocationContext) -> AsyncGenerator[Event, None]:
        s = context.session.state
        signal = "HIGH RISK (mock IP country mismatch flag)" if s.get("ip_country_mismatch") else "LOW RISK (clean device/IP)"
        report = f"[Fraud Agent] {signal}"
        yield Event(
            author=self.name,
            content=types.Content(role="assistant", parts=[types.Part(text=report)]),
            actions=EventActions(state_delta={"fraud_report": report}),
        )


class ComplianceGuardrailAgent(BaseAgent):
    """Deterministic post-check: never allow auto-APPROVE when Fraud is HIGH RISK or KYC FAILs."""

    async def _run_async_impl(self, context: InvocationContext) -> AsyncGenerator[Event, None]:
        s = context.session.state
        llm_decision = s.get("llm_decision", "")
        has_high_risk = "HIGH RISK" in s.get("fraud_report", "")
        has_kyc_fail = "FAIL" in s.get("kyc_report", "")

        if (has_high_risk or has_kyc_fail) and llm_decision.strip().upper().startswith("APPROVE"):
            final_decision = (
                "MANUAL_REVIEW (Guardrail Override): Upstream compliance flagged HIGH RISK / FAIL. "
                f"Blocked LLM auto-APPROVE.\nOriginal LLM Note: {llm_decision}"
            )
        else:
            final_decision = llm_decision

        yield Event(
            author=self.name,
            content=types.Content(role="assistant", parts=[types.Part(text=final_decision)]),
            actions=EventActions(state_delta={"final_decision": final_decision}),
        )


async def main():
    model = get_adk_model()

    credit_risk_agent = LlmAgent(
        name="credit_risk_agent",
        model=model,
        instruction="You are a FinTech credit risk analyst. Give a 1-sentence risk assessment for the applicant stats.",
        output_key="credit_report",
    )

    parallel_checks = ParallelAgent(
        name="ParallelComplianceChecks",
        sub_agents=[KycAgent(name="kyc_agent"), credit_risk_agent, FraudCheckAgent(name="fraud_check_agent")],
    )

    underwriter_decision_agent = LlmAgent(
        name="underwriter_decision_agent",
        model=model,
        instruction=(
            "You are a senior loan underwriter. Based on these 3 reports, output APPROVE, MANUAL_REVIEW, or REJECT "
            "with a 2-sentence justification:\n\n"
            "{kyc_report}\n{credit_report}\n{fraud_report}"
        ),
        output_key="llm_decision",
    )

    pipeline = SequentialAgent(
        name="FintechUnderwritingPipeline",
        sub_agents=[parallel_checks, underwriter_decision_agent, ComplianceGuardrailAgent(name="compliance_guardrail")],
    )

    app_name, user_id, session_id = "adk_fintech_demo", "underwriter_1", "loan_001"
    session_service = InMemorySessionService()
    await session_service.create_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id,
        state={"applicant_id": "Applicant-001 (synthetic)", "kyc_verified": True, "ip_country_mismatch": True},
    )
    runner = Runner(agent=pipeline, app_name=app_name, session_service=session_service)

    async for _ in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=types.Content(
            role="user",
            parts=[types.Part(text="Credit score: 735, Loan-to-income ratio: 0.32, Loan: $30,000")],
        ),
    ):
        pass

    s = (await session_service.get_session(app_name=app_name, user_id=user_id, session_id=session_id)).state
    print("\n--- Parallel Agent Reports ---")
    print(" ", s.get("kyc_report"))
    print("  [Credit Risk Agent]", s.get("credit_report"))
    print(" ", s.get("fraud_report"))
    print("\n--- Final Underwriting Decision (After Guardrail) ---\n", s.get("final_decision"))


if __name__ == "__main__":
    asyncio.run(main())
