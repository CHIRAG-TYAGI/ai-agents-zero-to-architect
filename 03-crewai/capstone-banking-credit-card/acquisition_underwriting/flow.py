"""Acquisition & Underwriting Flow (CrewAI Flow + Parallel Risk Checks + HITL Gate)."""

import sys
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import BaseModel, Field
from crewai import Agent, Crew, Process, Task
from crewai.flow.flow import Flow, and_, listen, start

from shared.mock_banking_store import calculate_eligible_limit_inr, is_valid_pan_format, mask_pan
from shared.model_provider import get_crewai_llm
from shared.schemas import CreditApplication


class UnderwritingFlowState(BaseModel):
    application: CreditApplication = Field(
        default_factory=lambda: CreditApplication(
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
        )
    )
    masked_pan: str = ""
    intake_ok: bool = False
    kyc_status: str = "FAIL"
    kyc_report: str = ""
    proposed_limit_inr: int = 0
    foir_ratio: float = 0.0
    bureau_report: str = ""
    fraud_risk: str = "HIGH"
    fraud_report: str = ""
    income_dti_report: str = ""
    underwriter_memo: str = ""
    final_decision: str = "REJECT"
    approved_limit_inr: int = 0
    guardrail_reason: str = ""
    officer_approved: Optional[bool] = None


class UnderwritingFlow(Flow[UnderwritingFlowState]):
    @start()
    def intake_and_mask_pan(self):
        app = self.state.application
        self.state.masked_pan = mask_pan(app.pan_synthetic)
        self.state.intake_ok = is_valid_pan_format(app.pan_synthetic) and app.age >= 21
        return self.state.intake_ok

    @listen(intake_and_mask_pan)
    def kyc_check(self):
        passed = self.state.intake_ok and self.state.application.kyc_verified
        self.state.kyc_status = "PASS" if passed else "FAIL"
        self.state.kyc_report = f"[KYC/AML] status={self.state.kyc_status} (masked_pan={self.state.masked_pan})"

    @listen(intake_and_mask_pan)
    def bureau_cibil_check(self):
        app = self.state.application
        lim, foir, note = calculate_eligible_limit_inr(
            app.cibil_score, app.monthly_income_inr, app.existing_monthly_emi_inr
        )
        self.state.proposed_limit_inr = lim
        self.state.foir_ratio = foir
        self.state.bureau_report = f"[Bureau/CIBIL] {note}"

    @listen(intake_and_mask_pan)
    def fraud_velocity_check(self):
        app = self.state.application
        if app.ip_country_mismatch or app.recent_applications_30d >= 4:
            self.state.fraud_risk = "HIGH"
        elif app.recent_applications_30d >= 2:
            self.state.fraud_risk = "MEDIUM"
        else:
            self.state.fraud_risk = "LOW"
        self.state.fraud_report = f"[Fraud] risk={self.state.fraud_risk}"

    @listen(intake_and_mask_pan)
    def income_dti_crew(self):
        app = self.state.application
        analyst = Agent(
            role="Income & FOIR Analyst",
            goal="Assess income stability in 1 concise sentence.",
            backstory="Conservative retail credit analyst.",
            llm=get_crewai_llm(temperature=0),
            allow_delegation=False,
        )
        task = Task(
            description=(
                f"Applicant {app.applicant_name} ({self.state.masked_pan}), "
                f"employment={app.employment_type}, income=INR {app.monthly_income_inr:,}, "
                f"EMI=INR {app.existing_monthly_emi_inr:,}. Give 1 stability sentence."
            ),
            expected_output="One sentence.",
            agent=analyst,
        )
        self.state.income_dti_report = Crew(agents=[analyst], tasks=[task], process=Process.sequential).kickoff().raw.strip()

    @listen(and_(kyc_check, bureau_cibil_check, fraud_velocity_check, income_dti_crew))
    def underwriter_and_regulatory_gate(self):
        underwriter = Agent(
            role="Senior Credit Underwriter",
            goal="Summarize the 4 risk reports in 2 sentences.",
            backstory="Experienced bank credit underwriter.",
            llm=get_crewai_llm(temperature=0),
            allow_delegation=False,
        )
        task = Task(
            description=(
                f"{self.state.kyc_report}\n{self.state.bureau_report}\n"
                f"{self.state.income_dti_report}\n{self.state.fraud_report}"
            ),
            expected_output="2-sentence underwriting memo.",
            agent=underwriter,
        )
        self.state.underwriter_memo = Crew(agents=[underwriter], tasks=[task], process=Process.sequential).kickoff().raw.strip()

        # Hard deterministic regulatory & HITL gate
        approved_limit = min(self.state.application.requested_limit_inr, self.state.proposed_limit_inr)
        if self.state.kyc_status != "PASS":
            self.state.final_decision, self.state.approved_limit_inr = "REJECT", 0
            self.state.guardrail_reason = "KYC/Intake validation failed."
        elif self.state.fraud_risk == "HIGH":
            self.state.final_decision, self.state.approved_limit_inr = "MANUAL_REVIEW", 0
            self.state.guardrail_reason = "Guardrail override: HIGH fraud risk blocks auto-approval."
        elif self.state.proposed_limit_inr == 0:
            self.state.final_decision, self.state.approved_limit_inr = "REJECT", 0
            self.state.guardrail_reason = "Ineligible for unsecured limit (low CIBIL or high FOIR)."
        elif approved_limit > 300000 or self.state.fraud_risk == "MEDIUM":
            if self.state.officer_approved is None:
                print(f"\n[HITL PAUSED]: Requested/Eligible INR {approved_limit:,} (>3L) or MEDIUM fraud risk.")
                self.state.officer_approved = input("Credit Officer - approve limit? (y/n): ").strip().lower() == "y"
            if self.state.officer_approved:
                self.state.final_decision, self.state.approved_limit_inr = "APPROVE", approved_limit
                self.state.guardrail_reason = f"Approved by Credit Officer for INR {approved_limit:,}."
            else:
                self.state.final_decision, self.state.approved_limit_inr = "REJECT", 0
                self.state.guardrail_reason = "Declined by Credit Officer during HITL review."
        else:
            self.state.final_decision, self.state.approved_limit_inr = "APPROVE", approved_limit
            self.state.guardrail_reason = f"Auto-approved within policy for INR {approved_limit:,}."
        return self.state


if __name__ == "__main__":
    out = UnderwritingFlow().kickoff()
    print("\n=== Underwriting Result ===")
    print("Masked PAN:", out.masked_pan)
    print("Decision:", out.final_decision, "| Approved Limit: INR", f"{out.approved_limit_inr:,}")
    print("Reason:", out.guardrail_reason)
    print("Memo:", out.underwriter_memo)
