"""End-to-End Banking Credit Card Acquisition Flow (CrewAI).

Composes:
  1. MarketingPrequalFlow (marketing_prequal)
  2. UnderwritingFlow     (acquisition_underwriting)
  3. Issuance/NBO Crew + Masked Audit Record
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import BaseModel, Field
from crewai import Agent, Crew, Process, Task
from crewai.flow.flow import Flow, listen, start

from marketing_prequal.flow import MarketingFlowState, MarketingPrequalFlow
from acquisition_underwriting.flow import UnderwritingFlow, UnderwritingFlowState
from shared.model_provider import get_crewai_llm
from shared.schemas import CreditApplication, LeadProfile


class E2EBankingState(BaseModel):
    lead: LeadProfile
    application: CreditApplication
    officer_approved: Optional[bool] = None
    marketing_status: str = ""
    marketing_pitch: str = ""
    underwriting_decision: str = ""
    approved_limit_inr: int = 0
    guardrail_reason: str = ""
    masked_pan: str = ""
    customer_communication: str = ""
    audit_record: dict = Field(default_factory=dict)


class EndToEndBankingFlow(Flow[E2EBankingState]):
    @start()
    def run_marketing_stage(self):
        mkt = MarketingPrequalFlow()
        mkt_state = mkt.kickoff(inputs={"lead": self.state.lead})
        self.state.marketing_status = mkt_state.marketing_status
        self.state.marketing_pitch = mkt_state.marketing_pitch
        return self.state.marketing_status

    @listen(run_marketing_stage)
    def run_underwriting_stage(self):
        uw = UnderwritingFlow()
        uw_state = uw.kickoff(
            inputs={"application": self.state.application, "officer_approved": self.state.officer_approved}
        )
        self.state.underwriting_decision = uw_state.final_decision
        self.state.approved_limit_inr = uw_state.approved_limit_inr
        self.state.guardrail_reason = uw_state.guardrail_reason
        self.state.masked_pan = uw_state.masked_pan
        return self.state.underwriting_decision

    @listen(run_underwriting_stage)
    def issuance_nbo_and_audit(self):
        comms = Agent(
            role="Banking Customer Decision Specialist",
            goal="Write clear 2-sentence card approval or decline + Secured FD Next-Best-Offer.",
            backstory="Transparent, RBI-compliant customer communications officer.",
            llm=get_crewai_llm(temperature=0.1),
            allow_delegation=False,
        )
        task = Task(
            description=(
                f"Decision: {self.state.underwriting_decision}, Limit: INR {self.state.approved_limit_inr:,}, "
                f"Reason: {self.state.guardrail_reason}. "
                "If APPROVE: welcome note + 'T&C apply'. "
                "If REJECT (not KYC fail): polite reason + offer 'Apex Pragati Secured FD Card' (INR 0 fee). "
                "If MANUAL_REVIEW: explain review is in progress."
            ),
            expected_output="2-sentence customer communication.",
            agent=comms,
        )
        self.state.customer_communication = Crew(agents=[comms], tasks=[task], process=Process.sequential).kickoff().raw.strip()
        self.state.audit_record = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "application_id": self.state.application.application_id,
            "masked_pan": self.state.masked_pan,
            "marketing_status": self.state.marketing_status,
            "final_decision": self.state.underwriting_decision,
            "approved_limit_inr": self.state.approved_limit_inr,
            "guardrail_reason": self.state.guardrail_reason,
        }
        return self.state


if __name__ == "__main__":
    init = E2EBankingState(
        lead=LeadProfile(lead_id="L-CREW-1", city="Pune", monthly_income_inr=85000, primary_spend_category="groceries_upi"),
        application=CreditApplication(
            application_id="APP-CREW-01",
            applicant_name="Neha Sharma",
            pan_synthetic="ABCDE1234F",
            age=28,
            monthly_income_inr=85000,
            existing_monthly_emi_inr=10000,
            requested_card_id="CARD_RUPAY_CASHBACK",
            requested_limit_inr=200000,
            cibil_score=780,
        ),
        officer_approved=True,
    )
    out = EndToEndBankingFlow().kickoff(inputs=init.model_dump())
    print("\n=== E2E Result ===")
    print("Customer Message:\n", out.customer_communication)
    print("\nAudit Record:\n", json.dumps(out.audit_record, indent=2))
