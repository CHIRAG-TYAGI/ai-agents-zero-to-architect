"""Business Recipe 2 (CrewAI): FinTech Loan & Fraud Underwriting.

Flow + Crew:
  1. Three parallel @start() methods: kyc_check, credit_risk_crew, fraud_check
  2. @listen(and_(...)) fan-in -> Underwriter Crew + Deterministic Compliance Guardrail
"""

from pydantic import BaseModel
from crewai import Agent, Crew, Process, Task
from crewai.flow.flow import Flow, and_, listen, start

from model_provider import get_crewai_llm


class UnderwritingFlowState(BaseModel):
    applicant_id: str = "Applicant-001 (synthetic)"
    credit_score: int = 735
    annual_income: float = 95000.0
    loan_amount: float = 30000.0
    kyc_verified: bool = True
    ip_country_mismatch: bool = True
    kyc_report: str = ""
    credit_report: str = ""
    fraud_report: str = ""
    final_decision: str = ""


class FintechUnderwritingFlow(Flow[UnderwritingFlowState]):
    @start()
    def kyc_check(self):
        status = "PASS" if self.state.kyc_verified else "FAIL"
        self.state.kyc_report = f"[KYC] {self.state.applicant_id}: {status}"
        return self.state.kyc_report

    @start()
    def credit_risk_crew(self):
        llm = get_crewai_llm(temperature=0)
        analyst = Agent(
            role="FinTech Credit Risk Analyst",
            goal="Give a concise 1-sentence credit risk assessment.",
            backstory="Conservative consumer credit risk analyst.",
            llm=llm,
            allow_delegation=False,
        )
        ratio = self.state.loan_amount / max(self.state.annual_income, 1.0)
        task = Task(
            description=(
                f"Assess credit score {self.state.credit_score}, loan-to-income ratio {ratio:.2f}, "
                f"loan ${self.state.loan_amount:,.0f} in 1 sentence."
            ),
            expected_output="One concise credit risk sentence.",
            agent=analyst,
        )
        res = Crew(agents=[analyst], tasks=[task], process=Process.sequential).kickoff()
        self.state.credit_report = f"[Credit Risk] {res.raw.strip()}"
        return self.state.credit_report

    @start()
    def fraud_check(self):
        signal = "HIGH RISK (mock IP country mismatch)" if self.state.ip_country_mismatch else "LOW RISK"
        self.state.fraud_report = f"[Fraud] {signal}"
        return self.state.fraud_report

    @listen(and_(kyc_check, credit_risk_crew, fraud_check))
    def underwriter_and_guardrail(self):
        llm = get_crewai_llm(temperature=0)
        underwriter = Agent(
            role="Senior Loan Underwriter",
            goal="Output APPROVE, MANUAL_REVIEW, or REJECT with 2 sentences based on all 3 reports.",
            backstory="Follows strict fraud and compliance rules.",
            llm=llm,
            allow_delegation=False,
        )
        task = Task(
            description=f"{self.state.kyc_report}\n{self.state.credit_report}\n{self.state.fraud_report}",
            expected_output="Decision starting with APPROVE, MANUAL_REVIEW, or REJECT.",
            agent=underwriter,
        )
        llm_out = Crew(agents=[underwriter], tasks=[task], process=Process.sequential).kickoff().raw.strip()

        # Deterministic guardrail: never let LLM auto-APPROVE when Fraud is HIGH RISK or KYC FAILs
        if ("HIGH RISK" in self.state.fraud_report or "FAIL" in self.state.kyc_report) and llm_out.upper().startswith(
            "APPROVE"
        ):
            self.state.final_decision = (
                f"MANUAL_REVIEW (Guardrail Override): Blocked LLM auto-APPROVE due to compliance risk.\nLLM Note: {llm_out}"
            )
        else:
            self.state.final_decision = llm_out
        return self.state.final_decision


if __name__ == "__main__":
    flow = FintechUnderwritingFlow()
    decision = flow.kickoff()
    print("\n--- Parallel Reports ---")
    print(" ", flow.state.kyc_report)
    print(" ", flow.state.credit_report)
    print(" ", flow.state.fraud_report)
    print("\n--- Final Underwriting Decision ---\n", decision)
