"""Acquisition & Underwriting Agents (Google ADK).

Agents:
  1. ApplicationIntakeAgent    (BaseAgent) -> Validates age/PAN, masks PII into session.state
  2. ParallelRiskEngine        (ParallelAgent):
       a. KycAmlAgent          (BaseAgent) -> Synthetic KYC & sanctions check
       b. BureauCibilAgent     (BaseAgent) -> CIBIL score band & deterministic INR limit
       c. IncomeDtiAgent       (LlmAgent)  -> Qualitative FOIR & employment stability view
       d. FraudVelocityAgent   (BaseAgent) -> IP mismatch & 30-day velocity check
  3. CreditUnderwriterAgent    (LlmAgent)  -> Synthesizes all 4 risk reports
  4. RegulatoryHitlGateAgent   (BaseAgent) -> Hard compliance override + >3L HITL pause
"""

from typing import AsyncGenerator

from google.adk.agents import BaseAgent, LlmAgent, ParallelAgent, SequentialAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions
from google.genai import types

from shared.mock_banking_store import calculate_eligible_limit_inr, is_valid_pan_format, mask_pan


class ApplicationIntakeAgent(BaseAgent):
    """Validates synthetic application fields and strips raw PAN before any LLM runs."""

    async def _run_async_impl(self, context: InvocationContext) -> AsyncGenerator[Event, None]:
        app = dict(context.session.state.get("application", {}))
        raw_pan = app.pop("pan_synthetic", "")
        pan_valid = is_valid_pan_format(raw_pan)
        masked_pan = mask_pan(raw_pan)
        age_ok = int(app.get("age", 0)) >= 21
        app["pan_masked"] = masked_pan

        intake_ok = pan_valid and age_ok
        summary = (
            f"Intake {'PASS' if intake_ok else 'FAIL'}: "
            f"applicant={app.get('applicant_name')}, masked_pan={masked_pan}, "
            f"age={app.get('age')}, requested_limit=INR {app.get('requested_limit_inr', 0):,}."
        )
        yield Event(
            author=self.name,
            content=types.Content(role="assistant", parts=[types.Part(text=summary)]),
            actions=EventActions(
                state_delta={
                    "application": app,
                    "masked_pan": masked_pan,
                    "temp:intake_ok": intake_ok,
                    "intake_summary": summary,
                }
            ),
        )


class KycAmlAgent(BaseAgent):
    async def _run_async_impl(self, context: InvocationContext) -> AsyncGenerator[Event, None]:
        s = context.session.state
        app = s.get("application", {})
        passed = bool(s.get("temp:intake_ok", False)) and bool(app.get("kyc_verified", False))
        status = "PASS" if passed else "FAIL"
        report = f"[KYC/AML] status={status} (masked_pan={s.get('masked_pan')}, ckyc_verified={app.get('kyc_verified')})"
        yield Event(
            author=self.name,
            content=types.Content(role="assistant", parts=[types.Part(text=report)]),
            actions=EventActions(state_delta={"kyc_status": status, "kyc_report": report}),
        )


class BureauCibilAgent(BaseAgent):
    async def _run_async_impl(self, context: InvocationContext) -> AsyncGenerator[Event, None]:
        app = context.session.state.get("application", {})
        cibil = int(app.get("cibil_score", 0))
        income = int(app.get("monthly_income_inr", 0))
        emi = int(app.get("existing_monthly_emi_inr", 0))
        max_limit, foir, note = calculate_eligible_limit_inr(cibil, income, emi)
        report = f"[Bureau/CIBIL] {note}"
        yield Event(
            author=self.name,
            content=types.Content(role="assistant", parts=[types.Part(text=report)]),
            actions=EventActions(
                state_delta={"proposed_limit_inr": max_limit, "foir_ratio": foir, "bureau_report": report}
            ),
        )


class FraudVelocityAgent(BaseAgent):
    async def _run_async_impl(self, context: InvocationContext) -> AsyncGenerator[Event, None]:
        app = context.session.state.get("application", {})
        ip_mismatch = bool(app.get("ip_country_mismatch", False))
        velocity = int(app.get("recent_applications_30d", 1))
        if ip_mismatch or velocity >= 4:
            risk = "HIGH"
            detail = f"ip_mismatch={ip_mismatch}, velocity_30d={velocity}"
        elif velocity >= 2:
            risk = "MEDIUM"
            detail = f"velocity_30d={velocity}"
        else:
            risk = "LOW"
            detail = "clean device/velocity"
        report = f"[Fraud/Velocity] risk={risk} ({detail})"
        yield Event(
            author=self.name,
            content=types.Content(role="assistant", parts=[types.Part(text=report)]),
            actions=EventActions(state_delta={"fraud_risk": risk, "fraud_report": report}),
        )


class RegulatoryHitlGateAgent(BaseAgent):
    """Hard deterministic policy gate: blocks unsafe auto-approvals and triggers >3L HITL."""

    async def _run_async_impl(self, context: InvocationContext) -> AsyncGenerator[Event, None]:
        s = context.session.state
        app = s.get("application", {})
        kyc_status = s.get("kyc_status", "FAIL")
        fraud_risk = s.get("fraud_risk", "HIGH")
        max_limit = int(s.get("proposed_limit_inr", 0))
        requested = int(app.get("requested_limit_inr", 0))
        approved_limit = min(requested, max_limit) if max_limit > 0 else 0

        if kyc_status != "PASS":
            decision, reason, hitl = "REJECT", "KYC/Intake validation failed.", False
        elif fraud_risk == "HIGH":
            decision, reason, hitl = "MANUAL_REVIEW", "Guardrail override: HIGH fraud risk blocks auto-approval.", False
        elif max_limit == 0:
            decision, reason, hitl = "REJECT", "Ineligible for unsecured limit (low CIBIL or high FOIR).", False
        elif approved_limit > 300000 or fraud_risk == "MEDIUM":
            officer_ok = s.get("officer_approved")
            if officer_ok is None:
                decision = "MANUAL_REVIEW"
                reason = f"HITL required: limit INR {approved_limit:,} (>3L) or MEDIUM fraud risk."
                hitl = True
            elif officer_ok is True:
                decision, reason, hitl = "APPROVE", f"Approved by Senior Credit Officer for INR {approved_limit:,}.", False
            else:
                decision, reason, hitl = "REJECT", "Declined by Senior Credit Officer during HITL review.", False
        else:
            decision, reason, hitl = "APPROVE", f"Auto-approved within policy for INR {approved_limit:,}.", False

        yield Event(
            author=self.name,
            content=types.Content(role="assistant", parts=[types.Part(text=f"{decision}: {reason}")]),
            actions=EventActions(
                escalate=hitl,
                state_delta={
                    "final_decision": decision,
                    "approved_limit_inr": approved_limit if decision == "APPROVE" else 0,
                    "guardrail_reason": reason,
                    "hitl_pending": hitl,
                },
            ),
        )


def build_underwriting_pipeline(model) -> SequentialAgent:
    """Build the segregated Credit Card Acquisition & Underwriting ADK pipeline."""
    income_dti_agent = LlmAgent(
        name="income_dti_agent",
        model=model,
        instruction=(
            "You are a bank credit analyst. Review the applicant's employment type, monthly income (INR), "
            "and existing EMI from this summary and give a 1-sentence stability note:\n{intake_summary}"
        ),
        output_key="income_dti_report",
    )

    parallel_risk_engine = ParallelAgent(
        name="ParallelRiskEngine",
        sub_agents=[
            KycAmlAgent(name="kyc_aml_agent"),
            BureauCibilAgent(name="bureau_cibil_agent"),
            income_dti_agent,
            FraudVelocityAgent(name="fraud_velocity_agent"),
        ],
    )

    credit_underwriter_agent = LlmAgent(
        name="credit_underwriter_agent",
        model=model,
        instruction=(
            "Summarize the underwriting recommendation in 2 concise sentences based on these 4 reports:\n"
            "{kyc_report}\n{bureau_report}\n{income_dti_report}\n{fraud_report}"
        ),
        output_key="underwriter_memo",
    )

    return SequentialAgent(
        name="AcquisitionUnderwritingPipeline",
        sub_agents=[
            ApplicationIntakeAgent(name="application_intake_agent"),
            parallel_risk_engine,
            credit_underwriter_agent,
            RegulatoryHitlGateAgent(name="regulatory_hitl_gate"),
        ],
    )
