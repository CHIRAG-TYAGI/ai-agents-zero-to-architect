"""End-to-End Banking Funnel Orchestrator (Google ADK).

Composes:
  1. marketing_prequal        -> Segmentation, personalized card pitch, DND/copy guardrails
  2. acquisition_underwriting -> Intake, 4 parallel risk checks, limit sizing, HITL gate
  3. IssuanceAndNboAgent      -> Welcome Pack (APPROVE) OR Adverse Action + Secured Card NBO (REJECT)
  4. AuditSummaryAgent        -> Masked compliance audit record
"""

from datetime import datetime, timezone
from typing import AsyncGenerator

from google.adk.agents import BaseAgent, LlmAgent, SequentialAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions
from google.genai import types

from marketing_prequal.agents import build_marketing_pipeline
from acquisition_underwriting.agents import build_underwriting_pipeline


class AuditSummaryAgent(BaseAgent):
    """Generates an immutable, PII-masked compliance audit trail."""

    async def _run_async_impl(self, context: InvocationContext) -> AsyncGenerator[Event, None]:
        s = context.session.state
        app = s.get("application", {})
        audit = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "application_id": app.get("application_id", "UNKNOWN"),
            "masked_pan": s.get("masked_pan", "UNKNOWN"),
            "marketing_status": s.get("marketing_status", "N/A"),
            "kyc_status": s.get("kyc_status", "N/A"),
            "fraud_risk": s.get("fraud_risk", "N/A"),
            "final_decision": s.get("final_decision", "N/A"),
            "approved_limit_inr": s.get("approved_limit_inr", 0),
            "guardrail_reason": s.get("guardrail_reason", ""),
        }
        yield Event(
            author=self.name,
            content=types.Content(role="assistant", parts=[types.Part(text=f"Audit logged for {audit['application_id']}")]),
            actions=EventActions(state_delta={"audit_record": audit}),
        )


def build_e2e_banking_pipeline(model) -> SequentialAgent:
    """Compose Marketing + Underwriting + Issuance/NBO + Audit into one E2E ADK pipeline."""
    marketing_stage = build_marketing_pipeline(model)
    underwriting_stage = build_underwriting_pipeline(model)

    issuance_and_nbo_agent = LlmAgent(
        name="issuance_and_nbo_agent",
        model=model,
        instruction=(
            "You are the bank's customer decision communications agent.\n"
            "Final underwriting decision: {final_decision}\n"
            "Approved limit (INR): {approved_limit_inr}\n"
            "Policy reason: {guardrail_reason}\n"
            "Marketing pitch context: {marketing_pitch}\n\n"
            "Rules:\n"
            "- If APPROVE: write a warm 2-sentence card approval & limit welcome note with 'T&C apply'.\n"
            "- If MANUAL_REVIEW: write a polite 2-sentence status note saying the application is under security/credit review.\n"
            "- If REJECT and KYC passed: explain the reason politely and offer our Next-Best-Offer: "
            "'Apex Pragati Secured FD Card' (INR 0 annual fee, FD-backed credit builder).\n"
            "- If REJECT due to KYC failure: politely state KYC verification could not be completed."
        ),
        output_key="customer_communication",
    )

    return SequentialAgent(
        name="EndToEndCreditCardAcquisition",
        sub_agents=[
            marketing_stage,
            underwriting_stage,
            issuance_and_nbo_agent,
            AuditSummaryAgent(name="audit_summary_agent"),
        ],
    )
